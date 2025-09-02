from django.contrib import admin
from .models import User, Supplier, Product, Order, Payment

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
	list_display = ('username', 'email', 'user_type', 'phone', 'location')
	search_fields = ('username', 'email', 'phone')

@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
	list_display = ('farm_name', 'user', 'id_number', 'contact', 'approved')
	search_fields = ('farm_name', 'user__username', 'id_number')
	list_filter = ('approved',)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
	list_display = ('name', 'category', 'supplier', 'price', 'approved', 'created_at')
	search_fields = ('name', 'category', 'supplier__farm_name')
	list_filter = ('category', 'approved')

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
	list_display = ('pk', 'buyer', 'product', 'quantity', 'status', 'delivery_option', 'assigned_rider', 'created_at')
	search_fields = ('buyer__username', 'product__name')
	list_filter = ('status', 'delivery_option')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
	list_display = ('order', 'amount', 'mpesa_receipt', 'status', 'created_at')
	search_fields = ('order__pk', 'mpesa_receipt')
	list_filter = ('status',)
