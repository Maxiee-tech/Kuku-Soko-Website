
from django.contrib.auth.decorators import login_required
# --- MPESA Callback View ---
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
import json

@csrf_exempt
@require_POST
def mpesa_callback(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        print('MPESA CALLBACK DATA:', data)
        # Extract order/account reference and mpesa receipt
        body = data.get('Body', {})
        stk_callback = body.get('stkCallback', {})
        result_code = stk_callback.get('ResultCode')
        metadata = stk_callback.get('CallbackMetadata', {})
        items = metadata.get('Item', [])
        mpesa_receipt = None
        amount = None
        for item in items:
            if item.get('Name') == 'MpesaReceiptNumber':
                mpesa_receipt = item.get('Value')
            if item.get('Name') == 'Amount':
                amount = item.get('Value')
        account_ref = None
        for item in items:
            if item.get('Name') == 'AccountReference':
                account_ref = item.get('Value')
        # Find the latest pending Payment and mark as paid
        if result_code == 0 and mpesa_receipt and amount:
            payment = Payment.objects.filter(status='pending').order_by('-created_at').first()
            if payment:
                payment.status = 'paid'
                payment.mpesa_receipt = mpesa_receipt
                payment.amount = amount
                payment.save()
        return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})
    except Exception as e:
        print('MPESA CALLBACK ERROR:', str(e))
        return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Failed'})

# Payment status endpoint for AJAX polling
from django.views.decorators.http import require_GET
@login_required
@require_GET
def payment_status_view(request, order_id):
    try:
        payment = Payment.objects.get(order__id=order_id)
        return JsonResponse({'status': payment.status})
    except Payment.DoesNotExist:
        return JsonResponse({'status': 'not_found'})

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.template.loader import render_to_string
from django.core.mail import send_mail
from django.contrib.sites.shortcuts import get_current_site
from django.contrib.auth.tokens import default_token_generator
from marketplace.models import User, Product, Order, Payment
import requests
import base64
import datetime
from django.http import JsonResponse

@login_required
def checkout_view(request):
    cart = request.session.get('cart', {})
    cart_items = []
    cart_total = 0
    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(id=product_id)
            total = product.price * quantity
            cart_items.append({'product': product, 'quantity': quantity, 'total': total})
            cart_total += total
        except Product.DoesNotExist:
            continue
    success = False
    if request.method == 'POST' and cart_items:
        delivery_option = request.POST.get('delivery_option', 'pickup')
        for item in cart_items:
            Order.objects.create(
                buyer=request.user,
                product=item['product'],
                quantity=item['quantity'],
                status='pending',
                delivery_option=delivery_option
            )
        request.session['cart'] = {}
        success = True
        cart_items = []
        cart_total = 0
    return render(request, 'checkout.html', {'cart_items': cart_items, 'cart_total': cart_total, 'success': success})

# MPESA Daraja API credentials (replace with your actual credentials)
MPESA_CONSUMER_KEY = 'yuawS1rr3TOwLDbLJexcdiGMJLUwBb7DwglcAB3LKXjES36k'
MPESA_CONSUMER_SECRET = '3NdrubGF8tDWjke4rmEnuAxCmW3C7P9fPfwpOdAOG87Zu9CgSwGwZ7MvN7qnrhtJ'
MPESA_SHORTCODE = '174379'  # Test Shortcode
MPESA_PASSKEY = 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919'
MPESA_BASE_URL = 'https://sandbox.safaricom.co.ke'
MPESA_CALLBACK_URL = 'https://4a1639e48ca8.ngrok-free.app/callback/'

def get_mpesa_access_token():
    url = f"{MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    response = requests.get(url, auth=(MPESA_CONSUMER_KEY, MPESA_CONSUMER_SECRET))
    return response.json().get('access_token')

@login_required
def mpesa_stk_push_view(request):
    if request.method == 'POST':
        phone = request.POST.get('phone')
        amount = request.POST.get('amount')
        # Validate amount
        try:
            amount = int(amount)
            if amount < 1:
                return JsonResponse({'success': False, 'message': 'Minimum payment amount is Ksh 1.'})
        except (TypeError, ValueError):
            return JsonResponse({'success': False, 'message': 'Invalid amount. Please enter a positive number.'})
        if not phone:
            return JsonResponse({'success': False, 'message': 'Phone is required.'})
        access_token = get_mpesa_access_token()
        timestamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
        password = base64.b64encode((MPESA_SHORTCODE + MPESA_PASSKEY + timestamp).encode()).decode()
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        payload = {
            "BusinessShortCode": MPESA_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone,
            "PartyB": MPESA_SHORTCODE,
            "PhoneNumber": phone,
            "CallBackURL": MPESA_CALLBACK_URL,
            "AccountReference": "KukuSokoOrder",
            "TransactionDesc": "Order Payment"
        }
        stk_url = f"{MPESA_BASE_URL}/mpesa/stkpush/v1/processrequest"
        res = requests.post(stk_url, json=payload, headers=headers)
        res_data = res.json()
        if res_data.get('ResponseCode') == '0':
            # Get the latest order for this user
            order = Order.objects.filter(buyer=request.user).order_by('-created_at').first()
            return JsonResponse({'success': True, 'message': 'STK push sent. Check your phone to complete payment.', 'order_id': order.id if order else None})
        else:
            return JsonResponse({'success': False, 'message': res_data.get('errorMessage', 'Failed to initiate payment.')})
    return JsonResponse({'success': False, 'message': 'Invalid request.'})

@login_required
def cart_add_view(request, product_id):
    if request.method == 'POST':
        quantity = int(request.POST.get('quantity', 1))
        cart = request.session.get('cart', {})
        cart[str(product_id)] = cart.get(str(product_id), 0) + quantity
        request.session['cart'] = cart
    return redirect('cart')

def product_detail_view(request, product_id):
    try:
        product = Product.objects.select_related('supplier').get(id=product_id, approved=True)
    except Product.DoesNotExist:
        return redirect('products')
    return render(request, 'product_detail.html', {'product': product})

@login_required
def add_product_view(request):
    if not hasattr(request.user, 'supplier_profile'):
        return redirect('dashboard')
    error = None
    if request.method == 'POST':
        name = request.POST.get('name')
        category = request.POST.get('category')
        price = request.POST.get('price')
        description = request.POST.get('description')
        photo = request.FILES.get('photo')
        if not name or not category or not price or not photo:
            error = 'All fields except description are required.'
        else:
            product = Product(
                supplier=request.user.supplier_profile,
                name=name,
                category=category,
                price=price,
                description=description,
                photo=photo,
                approved=False
            )
            product.save()
            return redirect('supplier_dashboard')
    categories = Product.CATEGORY_CHOICES
    return render(request, 'add_product.html', {'categories': categories, 'error': error})


@login_required
def payment_history_view(request):
    payments = Payment.objects.filter(order__buyer=request.user).select_related('order', 'order__product')
    return render(request, 'payment_history.html', {'payments': payments})

def order_tracking_view(request):
    order = None
    error = None
    if request.method == 'POST':
        order_id = request.POST.get('order_id')
        if order_id:
            try:
                order = Order.objects.select_related('product', 'payment').get(id=order_id)
            except Order.DoesNotExist:
                error = 'Order not found.'
    return render(request, 'order_tracking.html', {'order': order, 'error': error})


@login_required
def notifications_view(request):
    notifications = request.user.notifications.order_by('-created_at')
    return render(request, 'notifications.html', {'notifications': notifications})

@login_required
def mark_read_view(request, notification_id):
    if request.method == 'POST':
        notification = request.user.notifications.filter(id=notification_id).first()
        if notification:
            notification.is_read = True
            notification.save()
    return redirect('notifications')

def cart_view(request):
    cart = request.session.get('cart', {})
    cart_items = []
    cart_total = 0
    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(id=product_id)
            total = product.price * quantity
            cart_items.append({'product': product, 'quantity': quantity, 'total': total})
            cart_total += total
        except Product.DoesNotExist:
            continue
    return render(request, 'cart.html', {'cart_items': cart_items, 'cart_total': cart_total})

def cart_remove_view(request, product_id):
    if request.method == 'POST':
        cart = request.session.get('cart', {})
        cart.pop(str(product_id), None)
        request.session['cart'] = cart
    return redirect('cart')

def products_view(request):
    from marketplace.models import Product, Supplier
    products = Product.objects.filter(approved=True)
    category = request.GET.get('category')
    supplier_id = request.GET.get('supplier')
    if category:
        products = products.filter(category=category)
    if supplier_id:
        products = products.filter(supplier__id=supplier_id)
    categories = Product.CATEGORY_CHOICES
    suppliers = Supplier.objects.all()
    return render(request, 'products.html', {
        'products': products,
        'categories': categories,
        'suppliers': suppliers,
        'selected_category': category,
        'selected_supplier': supplier_id,
    })




def home(request):
    return render(request, 'home.html')

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            return render(request, 'login.html', {'error': 'Invalid username or password'})
    return render(request, 'login.html')

def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        user_type = request.POST.get('user_type')
        phone = request.POST.get('phone')
        location = request.POST.get('location')
        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {'error': 'Username already exists'})
        if User.objects.filter(email=email).exists():
            return render(request, 'register.html', {'error': 'Email already exists'})
        user = User.objects.create_user(username=username, email=email, password=password, user_type=user_type, phone=phone, location=location, is_active=True)
        login(request, user)
        return redirect('dashboard')
    return render(request, 'register.html')

def activate_account(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        login(request, user)
        return redirect('dashboard')
    else:
        return render(request, 'register.html', {'error': 'Activation link is invalid or expired.'})

def dashboard_view(request):
    if not request.user.is_authenticated:
        return redirect('login')
    user = request.user
    context = {'user': user}
    if user.user_type == 'buyer':
        context['orders'] = Order.objects.filter(user=user)
    elif user.user_type == 'supplier':
        context['products'] = Product.objects.filter(supplier=user.supplier_profile)
    return render(request, 'dashboard.html', context)

def logout_view(request):
    logout(request)
    return redirect('home')
