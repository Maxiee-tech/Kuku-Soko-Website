
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.decorators import api_view, permission_classes
from .models import User, Product, Order
from .serializers import UserSerializer, ProductSerializer, OrderSerializer

# Admin: Assign rider and update order status
@api_view(['POST'])
@permission_classes([IsAdminUser])
def assign_rider(request):
	order_id = request.data.get('order')
	rider_name = request.data.get('rider')
	try:
		order = Order.objects.get(pk=order_id)
	except Order.DoesNotExist:
		return Response({'error': 'Order not found.'}, status=404)
	order.assigned_rider = rider_name
	order.status = 'confirmed'
	order.save()
	return Response({'message': f'Rider {rider_name} assigned to order {order_id}.'})

# Admin or supplier: Update order delivery status
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def update_order_status(request):
	order_id = request.data.get('order')
	status_val = request.data.get('status')
	try:
		order = Order.objects.get(pk=order_id)
	except Order.DoesNotExist:
		return Response({'error': 'Order not found.'}, status=404)
	# Only admin, supplier, or assigned rider can update
	user = request.user
	is_admin = getattr(user, 'is_superuser', False)
	is_supplier = getattr(user, 'user_type', None) == 'supplier' and hasattr(user, 'supplier_profile') and order.product.supplier == user.supplier_profile
	is_rider = order.assigned_rider and order.assigned_rider == getattr(user, 'username', None)
	if not (is_admin or is_supplier or is_rider):
		return Response({'error': 'Not authorized.'}, status=403)
	order.status = status_val
	order.save()
	return Response({'message': f'Order {order_id} status updated to {status_val}.'})

# Admin analytics endpoint
@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_analytics(request):
	from django.db.models import Sum, Count
	from .models import Payment, Supplier, User
	total_sales = Payment.objects.filter(status='paid').aggregate(total=Sum('amount'))['total'] or 0
	supplier_count = Supplier.objects.count()
	active_user_count = User.objects.filter(is_active=True).count()
	return Response({
		'total_sales': total_sales,
		'supplier_count': supplier_count,
		'active_user_count': active_user_count,
	})
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mpesa_payment_initiate(request):
	# This is a placeholder for Daraja API integration
	# In production, you would call Safaricom's API here
	order_id = request.data.get('order')
	try:
		order = Order.objects.get(pk=order_id, buyer=request.user)
	except Order.DoesNotExist:
		return Response({'error': 'Order not found.'}, status=404)
	# Simulate payment initiation
	payment = getattr(order, 'payment', None)
	if not payment:
		from .models import Payment
		payment = Payment.objects.create(order=order, amount=order.product.price * order.quantity, status='pending')
	# In real integration, trigger STK push here and update status accordingly
	payment.status = 'paid'  # Simulate instant payment for MVP
	payment.save()
	return Response({'message': 'MPESA payment simulated. Order marked as paid.', 'payment_id': payment.pk, 'status': payment.status})
# Buyer: List own orders
class BuyerOrderListView(generics.ListAPIView):
	serializer_class = OrderSerializer
	permission_classes = [permissions.IsAuthenticated]

	def get_queryset(self):
		user = self.request.user
		if getattr(user, 'user_type', None) != 'buyer':
			return Order.objects.none()
		return Order.objects.filter(buyer=user)
# Supplier: List own products
class SupplierProductListView(generics.ListAPIView):
	serializer_class = ProductSerializer
	permission_classes = [permissions.IsAuthenticated]

	def get_queryset(self):
		user = self.request.user
		if getattr(user, 'user_type', None) != 'supplier':
			return Product.objects.none()
		supplier = getattr(user, 'supplier_profile', None)
		if not supplier:
			return Product.objects.none()
		return Product.objects.filter(supplier=supplier)

# Supplier: Update/Delete own product
class SupplierProductDetailView(generics.RetrieveUpdateDestroyAPIView):
	serializer_class = ProductSerializer
	permission_classes = [permissions.IsAuthenticated]
	lookup_field = 'pk'

	def get_queryset(self):
		user = self.request.user
		if getattr(user, 'user_type', None) != 'supplier':
			return Product.objects.none()
		supplier = getattr(user, 'supplier_profile', None)
		if not supplier:
			return Product.objects.none()
		return Product.objects.filter(supplier=supplier)


from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from .models import User, Product, Order
from .serializers import UserSerializer, ProductSerializer, OrderSerializer

# Supplier: Create product (protected)
class ProductCreateView(generics.CreateAPIView):
	serializer_class = ProductSerializer
	permission_classes = [permissions.IsAuthenticated]

	def perform_create(self, serializer):
		# Only allow suppliers to create products
		user = self.request.user
		if getattr(user, 'user_type', None) != 'supplier':
			raise PermissionDenied("Only suppliers can create products.")
		supplier = getattr(user, 'supplier_profile', None)
		if not supplier:
			raise PermissionDenied("No supplier profile found.")
		serializer.save(supplier=supplier)

# Buyer: Place order (protected)
class OrderCreateView(generics.CreateAPIView):
	serializer_class = OrderSerializer
	permission_classes = [permissions.IsAuthenticated]

	def perform_create(self, serializer):
		# Only allow buyers to place orders
		user = self.request.user
		if getattr(user, 'user_type', None) != 'buyer':
			raise PermissionDenied("Only buyers can place orders.")
		serializer.save(buyer=user)

# Protected user profile endpoint
class UserProfileView(APIView):
	permission_classes = [IsAuthenticated]

	def get(self, request):
		serializer = UserSerializer(request.user)
		return Response(serializer.data)

# User registration
class UserRegisterView(generics.CreateAPIView):
	queryset = User.objects.all()
	serializer_class = UserSerializer
	permission_classes = [permissions.AllowAny]

# JWT login
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
	@classmethod
	def get_token(cls, user):
		token = super().get_token(user)
		token['user_type'] = user.user_type
		return token

class MyTokenObtainPairView(TokenObtainPairView):
	serializer_class = MyTokenObtainPairSerializer

# Product list (public)
class ProductListView(generics.ListAPIView):
	queryset = Product.objects.filter(approved=True)
	serializer_class = ProductSerializer
	permission_classes = [permissions.AllowAny]
