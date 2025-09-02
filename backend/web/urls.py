from django.urls import path
from .views import home, login_view, register_view, dashboard_view, logout_view, activate_account, products_view, cart_view, cart_remove_view, notifications_view, mark_read_view, order_tracking_view, payment_history_view, add_product_view, product_detail_view, cart_add_view, checkout_view
from .views import mpesa_stk_push_view, mpesa_callback, payment_status_view
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('notifications/', notifications_view, name='notifications'),
    path('notifications/mark-read/<int:notification_id>/', mark_read_view, name='mark_read'),
    path('cart/', cart_view, name='cart'),
    path('cart/remove/<int:product_id>/', cart_remove_view, name='cart_remove'),
    path('cart/add/<int:product_id>/', cart_add_view, name='cart_add'),
    path('checkout/', checkout_view, name='checkout'),
    path('products/', products_view, name='products'),
    path('products/<int:product_id>/', product_detail_view, name='product_detail'),
    path('orders/track/', order_tracking_view, name='order_tracking'),
    path('payments/history/', payment_history_view, name='payment_history'),
    path('supplier/add-product/', add_product_view, name='add_product'),
    path('', home, name='home'),
    path('login/', login_view, name='login'),
    path('register/', register_view, name='register'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('logout/', logout_view, name='logout'),
    path('mpesa/stkpush/', mpesa_stk_push_view, name='mpesa_stkpush'),

    # MPESA callback endpoint
    path('callback/', mpesa_callback, name='mpesa_callback'),

    # Payment status polling endpoint
    path('payment/status/<int:order_id>/', payment_status_view, name='payment_status'),

    # Email verification
    path('activate/<uidb64>/<token>/', activate_account, name='activate'),

    # Password reset URLs
    path('password_reset/', auth_views.PasswordResetView.as_view(template_name='password_reset_form.html'), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(template_name='password_reset_done.html'), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='password_reset_confirm.html'), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(template_name='password_reset_complete.html'), name='password_reset_complete'),
]
