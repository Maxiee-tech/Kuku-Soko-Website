from django.contrib import admin
from django.urls import path, include
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from marketplace.models import Product, Order, Payment, Notification
from django.db.models import Sum

@login_required
def notifications_view(request):
    notifications = request.user.notifications.order_by('-created_at')
    return render(request, 'notifications.html', {'notifications': notifications})
@login_required
def supplier_dashboard_view(request):
    user = request.user
    products = orders = None
    if hasattr(user, 'user_type') and user.user_type == 'supplier' and hasattr(user, 'supplier_profile'):
        products = user.supplier_profile.products.all()
        from marketplace.models import Order
        orders = Order.objects.filter(product__supplier=user.supplier_profile).order_by('-created_at')[:20]
    return render(request, 'supplier_dashboard.html', {'products': products, 'orders': orders})

@login_required
def admin_dashboard_view(request):
    if not request.user.is_superuser:
        return redirect('dashboard')
    from marketplace.models import Order
    from django.db.models import Sum
    from marketplace.models import Payment, Supplier, User
    total_sales = Payment.objects.filter(status='paid').aggregate(total=Sum('amount'))['total'] or 0
    supplier_count = Supplier.objects.count()
    active_user_count = User.objects.filter(is_active=True).count()
    orders = Order.objects.all().order_by('-created_at')[:20]
    return render(request, 'admin_dashboard.html', {
        'total_sales': total_sales,
        'supplier_count': supplier_count,
        'active_user_count': active_user_count,
        'orders': orders
    })
@login_required
def payment_history_view(request):
    from marketplace.models import Payment
    payments = Payment.objects.filter(order__buyer=request.user).order_by('-created_at')
    return render(request, 'payment_history.html', {'payments': payments})
@login_required
@require_POST
def pay_order_view(request, order_id):
    from marketplace.models import Order, Payment, Notification
    try:
        order = Order.objects.get(pk=order_id, buyer=request.user)
    except Order.DoesNotExist:
        return render(request, 'checkout.html', {'error': 'Order not found.'})
    # Use Django test client to call the API view directly
    from django.test import Client
    client = Client()
    client.force_login(request.user)
    response = client.post('/api/payments/mpesa/', {'order': order_id})
    payment_status = None
    payment_msg = None
    if response.status_code == 200:
        payment_status = 'success'
        payment_msg = response.json().get('message', 'Payment processed.')
        # Notify buyer
        notif = Notification.objects.create(user=request.user, message=f"Payment successful for Order #{order.id}.")
        # Email alert
        if request.user.email:
            send_mail(
                'Payment Successful',
                notif.message,
                'no-reply@kukusoko.com',
                [request.user.email],
                fail_silently=True,
            )
    else:
        payment_status = 'error'
        payment_msg = 'Payment failed.'
    # Show payment status and message on checkout page
    return render(request, 'checkout.html', {'success': True, 'payment_status': payment_status, 'payment_message': payment_msg, 'order_id': order_id})
@login_required
def order_tracking_view(request):
    orders = None
    if hasattr(request.user, 'user_type') and request.user.user_type == 'buyer':
        orders = request.user.orders.all().order_by('-created_at')
    return render(request, 'order_tracking.html', {'orders': orders})
def get_cart(request):
    return request.session.get('cart', {})

def save_cart(request, cart):
    request.session['cart'] = cart
    request.session.modified = True

@login_required
def cart_view(request):
    cart = get_cart(request)
    cart_items = []
    cart_total = 0
    from marketplace.models import Product
    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(pk=product_id, approved=True)
            total = product.price * quantity
            cart_items.append({'product': product, 'quantity': quantity, 'total': total})
            cart_total += total
        except Product.DoesNotExist:
            continue
    return render(request, 'cart.html', {'cart_items': cart_items, 'cart_total': cart_total})

@require_POST
@login_required
def add_to_cart(request, pk):
    cart = get_cart(request)
    cart[str(pk)] = cart.get(str(pk), 0) + int(request.POST.get('quantity', 1))
    save_cart(request, cart)
    return redirect('cart')

@require_POST
@login_required
def remove_from_cart(request, pk):
    cart = get_cart(request)
    cart.pop(str(pk), None)
    save_cart(request, cart)
    return redirect('cart')

@login_required
def checkout_view(request):
    cart = get_cart(request)
    cart_items = []
    cart_total = 0
    from marketplace.models import Product, Order, Payment, Notification
    new_orders = []
    if request.method == 'POST':
        delivery_option = request.POST.get('delivery_option', 'pickup')
        for product_id, quantity in cart.items():
            try:
                product = Product.objects.get(pk=product_id, approved=True)
                order = Order.objects.create(buyer=request.user, product=product, quantity=quantity, delivery_option=delivery_option)
                new_orders.append(order)
                # Notify supplier
                supplier_user = product.supplier.user
                notif = Notification.objects.create(user=supplier_user, message=f"New order placed for your product '{product.name}' (Order #{order.id}).")
                # Email alert
                if supplier_user.email:
                    send_mail(
                        'New Order Notification',
                        notif.message,
                        'no-reply@kukusoko.com',
                        [supplier_user.email],
                        fail_silently=True,
                    )
            except Product.DoesNotExist:
                continue
        save_cart(request, {})
        return render(request, 'checkout.html', {'cart_items': [], 'cart_total': 0, 'success': True, 'new_orders': new_orders})
    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(pk=product_id, approved=True)
            total = product.price * quantity
            cart_items.append({'product': product, 'quantity': quantity, 'total': total})
            cart_total += total
        except Product.DoesNotExist:
            continue
    return render(request, 'checkout.html', {'cart_items': cart_items, 'cart_total': cart_total})
@login_required
def dashboard(request):
    user = request.user
    orders = products = None
    if hasattr(user, 'user_type') and user.user_type == 'buyer':
        orders = user.orders.all()
    elif hasattr(user, 'user_type') and user.user_type == 'supplier' and hasattr(user, 'supplier_profile'):
        products = user.supplier_profile.products.all()
    return render(request, 'dashboard.html', {'orders': orders, 'products': products})
"""
URL configuration for Kuku Soko project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

def logout_view(request):
    auth_logout(request)
    return redirect('home')

def home(request):
    return render(request, 'home.html')


def product_detail(request, pk):
    from django.shortcuts import get_object_or_404
    product = get_object_or_404(Product, pk=pk, approved=True)
    return render(request, 'product_detail.html', {'product': product})

def products(request):
    products = Product.objects.filter(approved=True)
    return render(request, 'products.html', {'products': products})

def register(request):
    error = None
    if request.method == 'POST':
        User = get_user_model()
        data = request.POST
        try:
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password'],
                user_type=data['user_type'],
                phone=data['phone'],
                location=data['location']
            )
            user.save()
            # Notify admin on new supplier registration
            if data['user_type'] == 'supplier':
                from marketplace.models import Notification
                UserModel = get_user_model()
                admins = UserModel.objects.filter(is_superuser=True)
                for admin in admins:
                    notif = Notification.objects.create(user=admin, message=f"New supplier registered: {user.username}")
                    # Email alert
                    if admin.email:
                        send_mail(
                            'New Supplier Registration',
                            notif.message,
                            'no-reply@kukusoko.com',
                            [admin.email],
                            fail_silently=True,
                        )
            return redirect('login')
        except Exception as e:
            error = str(e)
    return render(request, 'register.html', {'error': error})

def login_view(request):
    error = None
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)
            return redirect('home')
        else:
            error = 'Invalid username or password.'
    return render(request, 'login.html', {'error': error})

@login_required
@require_POST
def mark_notification_read(request, notification_id):
    from marketplace.models import Notification
    try:
        notification = Notification.objects.get(pk=notification_id, user=request.user)
        notification.is_read = True
        notification.save()
    except Notification.DoesNotExist:
        pass
    return redirect('notifications')

urlpatterns = [
    path('', home, name='home'),
    path('products/', products, name='products'),
    path('products/<int:pk>/', product_detail, name='product-detail'),
    path('register/', register, name='register'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard, name='dashboard'),
    path('supplier/dashboard/', supplier_dashboard_view, name='supplier-dashboard'),
    path('admin/dashboard/', admin_dashboard_view, name='admin-dashboard'),
    path('notifications/', notifications_view, name='notifications'),
    path('notifications/mark-read/<int:notification_id>/', mark_notification_read, name='mark-notification-read'),
    path('orders/track/', order_tracking_view, name='order-tracking'),
    path('payments/history/', payment_history_view, name='payment-history'),
    path('cart/', cart_view, name='cart'),
    path('cart/add/<int:pk>/', add_to_cart, name='add-to-cart'),
    path('cart/remove/<int:pk>/', remove_from_cart, name='remove-from-cart'),
    path('checkout/', checkout_view, name='checkout'),
    path('checkout/pay/<int:order_id>/', pay_order_view, name='pay-order'),
    path('admin/', admin.site.urls),
    path('api/', include('marketplace.urls')),
]
