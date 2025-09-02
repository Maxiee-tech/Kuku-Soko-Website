from django.db import models
from django.contrib.auth.models import AbstractUser

# Custom user model for buyers, suppliers, and admin
class User(AbstractUser):
	USER_TYPE_CHOICES = (
		('buyer', 'Buyer'),
		('supplier', 'Supplier'),
		('admin', 'Admin'),
	)
	user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='buyer')
	phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
	location = models.CharField(max_length=255, blank=True)

# Notification model
class Notification(models.Model):
	user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
	message = models.CharField(max_length=255)
	is_read = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self):
		return f"Notification for {self.user.username}: {self.message[:30]}"

class Supplier(models.Model):
	user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='supplier_profile')
	farm_name = models.CharField(max_length=255)
	id_number = models.CharField(max_length=20)
	contact = models.CharField(max_length=20)
	approved = models.BooleanField(default=False)

	def __str__(self):
		return self.farm_name


class Product(models.Model):
	CATEGORY_CHOICES = [
		('chicks', 'Chicks'),
		('chickens', 'Chickens'),
		('cocks', 'Cocks'),
		('eggs', 'Eggs'),
		('feeds', 'Feeds'),
		('equipment', 'Equipment'),
		('vet_meds', 'Vet Meds'),
	]
	supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='products')
	name = models.CharField(max_length=255)
	category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
	price = models.DecimalField(max_digits=10, decimal_places=2)
	photo = models.ImageField(upload_to='products/')
	description = models.TextField(blank=True)
	approved = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self):
		return self.name


class Order(models.Model):
	STATUS_CHOICES = [
		('pending', 'Pending'),
		('confirmed', 'Confirmed'),
		('delivered', 'Delivered'),
		('cancelled', 'Cancelled'),
	]
	buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
	product = models.ForeignKey(Product, on_delete=models.CASCADE)
	quantity = models.PositiveIntegerField()
	status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
	delivery_option = models.CharField(max_length=20, choices=[('pickup', 'Pickup'), ('delivery', 'Delivery')], default='pickup')
	assigned_rider = models.CharField(max_length=255, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self):
		return f"Order #{self.pk} by {self.buyer.username}"


class Payment(models.Model):
	order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
	amount = models.DecimalField(max_digits=10, decimal_places=2)
	mpesa_receipt = models.CharField(max_length=100, blank=True)
	status = models.CharField(max_length=20, choices=[('pending', 'Pending'), ('paid', 'Paid'), ('failed', 'Failed')], default='pending')
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self):
		return f"Payment for Order #{self.order.pk}"

# Create your models here.
