from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.core.mail import send_mail
from django.conf import settings
import csv, os, difflib, zipfile, io

from .forms import RegisterForm, TextSubmitForm
from .models import TextEntry
from .decorators import user_required, admin_required
from .law_reference import find_related_laws   # NEW


# ---------- Helper ----------
def _parse_summary(raw: str) -> dict:
    result = {"summary": None, "translation": None, "simplified": None}
    if not raw:
        return result
    mapping = {
        "[Summary]": "summary",
        "[Bengali Translation]": "translation",
        "[Simplified Bengali]": "simplified",
    }
    current_key = None
    current_lines = []
    for line in raw.splitlines():
        if line.strip() in mapping:
            if current_key:
                result[current_key] = "\n".join(current_lines).strip()
            current_key = mapping[line.strip()]
            current_lines = []
        else:
            current_lines.append(line)
    if current_key:
        result[current_key] = "\n".join(current_lines).strip()
    if not result["translation"] and not result["summary"]:
        result["translation"] = raw.strip()
    return result


# ---------- Auth ----------
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            role = getattr(getattr(user, 'profile', None), 'role', 'user')
            if role == 'admin':
                return redirect('admin_panel')
            return redirect('dashboard')
        messages.error(request, 'Invalid username or password.')
    return render(request, 'login.html')


def register_view(request):
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = User.objects.create_user(
            username=form.cleaned_data['username'],
            email=form.cleaned_data['email'],
            password=form.cleaned_data['password'],
        )
        login(request, user)
        return redirect('dashboard')
    return render(request, 'register.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


# ---------- Dashboard ----------
@user_required
def dashboard_view(request):
    initial = {}
    if request.method == 'GET' and 'prefill' in request.GET:
        initial['original_text'] = request.GET.get('prefill', '')

    form = TextSubmitForm(
        initial=initial,
        data=request.POST or None,
        files=request.FILES or None
    )

    if request.method == 'POST' and form.is_valid():
        original_text = (form.cleaned_data.get('original_text') or '').strip()
        upload_file = form.cleaned_data.get('upload_file')
        target_language = request.POST.get('target_language', 'Bengali')

        ok = True
        from .summarizer import summarize, PipelineError
        try:
            if upload_file:
                result = summarize(
                    file_bytes=upload_file.read(),
                    mime_type=form.file_mime_type(),
                    language=target_language,
                )
                original_text = result.get('source_text') or original_text
            else:
                result = summarize(original_text, language=target_language)
        except PipelineError as exc:
            form.add_error('upload_file' if upload_file else None, str(exc))
            ok = False

        if ok:
            parts = []
            if result.get("summary"):
                parts.append("[Summary]\n" + result["summary"])
            parts.append("[Bengali Translation]\n" + result["translation"])
            if result.get("simplified"):
                parts.append("[Simplified Bengali]\n" + result["simplified"])
            summary_text = "\n\n".join(parts)

            entry = TextEntry.objects.create(
                user=request.user,
                original_text=original_text,
                summary=summary_text,
                quality_flag=result.get('quality_flag', False),
                flag_reason=result.get('flag_reason', ''),
                target_language=target_language,
                trust_score=result.get('trust_score', 0),
                trust_label=result.get('trust_label', ''),
            )
            return redirect('dashboard')

    entries = TextEntry.objects.filter(user=request.user).order_by('-is_bookmarked', '-created_at')
    structured_entries = [
        {'entry': e, 'result': _parse_summary(e.summary)}
        for e in entries
    ]
    return render(request, 'dashboard.html', {
        'form': form,
        'structured_entries': structured_entries,
    })


# ---------- Delete Entry ----------
@user_required
def delete_entry_view(request, entry_id):
    entry = get_object_or_404(TextEntry, pk=entry_id, user=request.user)
    if request.method == 'POST':
        entry.delete()
    return redirect('dashboard')


# ---------- Submission Detail ----------
def submission_detail_view(request, entry_id):
    if not request.user.is_authenticated:
        return redirect('login')
    role = getattr(getattr(request.user, 'profile', None), 'role', 'user')
    if role == 'admin':
        entry = get_object_or_404(TextEntry, pk=entry_id)
        back_url = f'/admin-panel/user/{entry.user_id}/'
    else:
        entry = get_object_or_404(TextEntry, pk=entry_id, user=request.user)
        back_url = '/dashboard/'
    result = _parse_summary(entry.summary)

    # NEW: Find related laws
    related_laws = find_related_laws(entry.original_text)

    # Pre-filled content for the "Email This" mailto link
    email_subject = f'Legal Analysis #{entry.id}'
    email_body = f"""Submission #{entry.id}

Original Text:
{entry.original_text}

English Summary:
{result.get('summary')}

{entry.target_language} Translation:
{result.get('translation')}

Simplified {entry.target_language}:
{result.get('simplified')}

Trust Score: {entry.trust_label} ({entry.trust_score}/5)
"""

    return render(request, 'submission_detail.html', {
        'entry': entry,
        'result': result,
        'back_url': back_url,
        'related_laws': related_laws,   # pass to template
        'email_subject': email_subject,
        'email_body': email_body,
    })


# ---------- Legal Act Search ----------
_ACTS_CACHE = None

def _load_acts():
    global _ACTS_CACHE
    if _ACTS_CACHE is None:
        path = os.path.join(settings.BASE_DIR, 'dataset', 'Bangladesh Legal Acts Dataset.csv')
        with open(path, encoding='utf-8') as f:
            _ACTS_CACHE = list(csv.DictReader(f))
    return _ACTS_CACHE

def legal_search(request):
    query = request.GET.get('q', '').strip()
    results = []
    if query:
        q_lower = query.lower()
        acts = _load_acts()
        results = [
            r for r in acts
            if q_lower in r.get('act_title', '').lower()
            or q_lower in r.get('section', '').lower()
        ][:50]
    return render(request, 'legal_search.html', {'results': results, 'query': query})


# ---------- Toggle Bookmark ----------
def toggle_bookmark(request, entry_id):
    entry = get_object_or_404(TextEntry, id=entry_id, user=request.user)
    entry.is_bookmarked = not entry.is_bookmarked
    entry.save()
    return JsonResponse({'bookmarked': entry.is_bookmarked})


# ---------- Email Results ----------
def send_result_email(request, entry_id):
    entry = get_object_or_404(TextEntry, id=entry_id, user=request.user)
    if not request.user.email:
        messages.error(request, 'You have no email address on file.')
        return redirect('submission_detail', entry_id=entry.id)
    result = _parse_summary(entry.summary)
    body = f"""Submission #{entry.id}

Original Text:
{entry.original_text}

English Summary:
{result.get('summary')}

{entry.target_language} Translation:
{result.get('translation')}

Simplified {entry.target_language}:
{result.get('simplified')}

Trust Score: {entry.trust_label} ({entry.trust_score}/5)
"""
    send_mail(
        subject=f'Your Legal Analysis #{entry.id}',
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[request.user.email],
        fail_silently=False,
    )
    messages.success(request, 'Result emailed successfully!')
    return redirect('submission_detail', entry_id=entry.id)


# ---------- Toggle Share ----------
def toggle_share(request, entry_id):
    entry = get_object_or_404(TextEntry, id=entry_id, user=request.user)
    entry.is_public = not entry.is_public
    entry.save()
    return JsonResponse({'is_public': entry.is_public, 'token': str(entry.share_token)})


# ---------- Public Share ----------
def public_submission(request, token):
    entry = get_object_or_404(TextEntry, share_token=token, is_public=True)
    result = _parse_summary(entry.summary)
    return render(request, 'public_submission.html', {'entry': entry, 'result': result})


# ---------- Comparison ----------
def compare_view(request):
    id1 = request.GET.get('a')
    id2 = request.GET.get('b')
    if not id1 or not id2:
        return redirect('dashboard')
    e1 = get_object_or_404(TextEntry, id=id1, user=request.user)
    e2 = get_object_or_404(TextEntry, id=id2, user=request.user)
    diff = difflib.HtmlDiff().make_table(
        e1.original_text.splitlines(),
        e2.original_text.splitlines(),
        fromdesc=f'Submission #{id1}',
        todesc=f'Submission #{id2}',
        context=True,
        numlines=3
    )
    return render(request, 'compare.html', {'diff': diff, 'entry1': e1, 'entry2': e2})


# ---------- Batch Upload ----------
def batch_upload(request):
    if request.method == 'POST' and request.FILES.get('zip_file'):
        zf = request.FILES['zip_file']
        with zipfile.ZipFile(io.BytesIO(zf.read())) as z:
            for name in z.namelist():
                if name.lower().endswith('.pdf'):
                    pdf_bytes = z.read(name)
                    entry = TextEntry.objects.create(
                        user=request.user,
                        original_text='',
                        summary='',
                        target_language=request.POST.get('target_language', 'Bengali')
                    )
                    from .tasks import process_entry
                    process_entry.delay(entry.id, pdf_bytes, name)
        messages.success(request, 'Files queued for processing.')
        return redirect('dashboard')
    return render(request, 'batch_upload.html')


# ---------- Admin ----------
@admin_required
def admin_panel_view(request):
    users = User.objects.prefetch_related('entries').exclude(
        profile__role='admin'
    ).order_by('username')
    show_flagged = request.GET.get('flagged') == '1'
    user_data = []
    for u in users:
        flagged_count = u.entries.filter(quality_flag=True).count()
        if show_flagged and flagged_count == 0:
            continue
        user_data.append({
            'user': u,
            'count': u.entries.count(),
            'flagged_count': flagged_count,
        })
    return render(request, 'admin_panel.html', {
        'user_data': user_data,
        'show_flagged': show_flagged,
    })


@admin_required
def admin_edit_user_view(request, user_id):
    target_user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        if username and username != target_user.username:
            if User.objects.filter(username=username).exclude(pk=user_id).exists():
                messages.error(request, f'Username "{username}" is already taken.')
                return redirect('admin_panel')
            target_user.username = username
        target_user.email = email
        target_user.save()
        messages.success(request, 'User updated successfully.')
    return redirect('admin_panel')


@admin_required
def admin_delete_user_view(request, user_id):
    target_user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        target_user.delete()
        messages.success(request, 'User deleted.')
    return redirect('admin_panel')


@admin_required
def user_detail_view(request, user_id):
    target_user = get_object_or_404(User, pk=user_id)
    entries = TextEntry.objects.filter(user=target_user).order_by('-created_at')
    structured_entries = [
        {'entry': e, 'result': _parse_summary(e.summary)}
        for e in entries
    ]
    return render(request, 'user_detail.html', {
        'target_user': target_user,
        'structured_entries': structured_entries,
    })


@admin_required
def admin_delete_entry_view(request, entry_id):
    entry = get_object_or_404(TextEntry, pk=entry_id)
    user_id = entry.user_id
    if request.method == 'POST':
        entry.delete()
        messages.success(request, 'Submission deleted.')
    return redirect('user_detail', user_id=user_id)