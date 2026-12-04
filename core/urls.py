from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Public
    path('', views.home_view, name='home'),
    path('books/', views.books_view, name='books'),
    path('categories/', views.categories_view, name='categories'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),

    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('signup/', views.signup_view, name='signup'),
    path('forgot-password/', auth_views.PasswordResetView.as_view(template_name='Library/auth/password_reset.html'), name='password_reset'),

    # Member Dashboard
    path('dashboard/', views.dashboard_overview, name='dashboard'),
    path('dashboard/borrowed/', views.my_borrowed_books, name='my_borrowed'),
    path('dashboard/wishlist/', views.my_wishlist, name='my_wishlist'),
    path('dashboard/profile/', views.profile_information, name='profile_info'),
    path('dashboard/password/', views.change_password_view, name='change_password'),

    # Staff / Admin Dashboard
    path('staff/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('staff/books/', views.admin_manage_books, name='admin_manage_books'),
    path('staff/books/<int:book_id>/add-copies/', views.admin_add_copies, name='admin_add_copies'),
    path('staff/books/<int:book_id>/delete/', views.admin_delete_book, name='admin_delete_book'),
    path('staff/users/<int:user_id>/delete/', views.admin_delete_user, name='admin_delete_user'),
    path('staff/returns/<int:record_id>/complete/', views.admin_mark_returned, name='admin_mark_returned'),

    # Actions
    path('borrow/<int:book_id>/', views.borrow_book, name='borrow_book'),
    path('borrowed/<int:record_id>/return/', views.return_book, name='return_book'),
    path('wishlist/toggle/<int:book_id>/', views.toggle_wishlist, name='toggle_wishlist'),
]