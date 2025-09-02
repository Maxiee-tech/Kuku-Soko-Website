from django.urls import path
from .views import UserRegisterView, MyTokenObtainPairView, ProductListView, UserProfileView, ProductCreateView, OrderCreateView, SupplierProductListView, SupplierProductDetailView, BuyerOrderListView, mpesa_payment_initiate, admin_analytics, assign_rider, update_order_status
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    path('register/', UserRegisterView.as_view(), name='register'),
    path('login/', MyTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('products/', ProductListView.as_view(), name='product-list'),
    path('profile/', UserProfileView.as_view(), name='user-profile'),
    path('products/create/', ProductCreateView.as_view(), name='product-create'),
    path('orders/create/', OrderCreateView.as_view(), name='order-create'),
    path('products/mine/', SupplierProductListView.as_view(), name='supplier-product-list'),
    path('products/<int:pk>/', SupplierProductDetailView.as_view(), name='supplier-product-detail'),
    path('orders/mine/', BuyerOrderListView.as_view(), name='buyer-order-list'),
    path('payments/mpesa/', mpesa_payment_initiate, name='mpesa-payment-initiate'),
    path('admin/analytics/', admin_analytics, name='admin-analytics'),
    path('orders/assign-rider/', assign_rider, name='assign-rider'),
    path('orders/update-status/', update_order_status, name='update-order-status'),
]
