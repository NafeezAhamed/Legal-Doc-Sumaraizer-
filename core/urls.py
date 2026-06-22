from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),

    # Dashboard & entries
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('dashboard/delete/<int:entry_id>/', views.delete_entry_view, name='delete_entry'),
    path('submission/<int:entry_id>/', views.submission_detail_view, name='submission_detail'),

    # Admin
    path('admin-panel/', views.admin_panel_view, name='admin_panel'),
    path('admin-panel/user/<int:user_id>/', views.user_detail_view, name='user_detail'),
    path('admin-panel/user/<int:user_id>/edit/', views.admin_edit_user_view, name='admin_edit_user'),
    path('admin-panel/user/<int:user_id>/delete/', views.admin_delete_user_view, name='admin_delete_user'),
    path('admin-panel/entry/<int:entry_id>/delete/', views.admin_delete_entry_view, name='admin_delete_entry'),

    # NEW: Legal Search
    path('legal-search/', views.legal_search, name='legal_search'),

    # NEW: Bookmark toggle
    path('submission/<int:entry_id>/bookmark/', views.toggle_bookmark, name='toggle_bookmark'),

    # NEW: Email results
    path('submission/<int:entry_id>/email/', views.send_result_email, name='send_result_email'),

    # NEW: Share toggle
    path('submission/<int:entry_id>/share/', views.toggle_share, name='toggle_share'),

    # NEW: Public share
    path('share/<uuid:token>/', views.public_submission, name='public_submission'),

    # NEW: Comparison
    path('compare/', views.compare_view, name='compare'),

    # NEW: Batch upload
    path('batch-upload/', views.batch_upload, name='batch_upload'),
]