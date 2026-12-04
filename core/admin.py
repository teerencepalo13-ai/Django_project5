from django.contrib import admin
from .models import Book, Category, UserProfile, BorrowRecord, WishlistItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'available_copies', 'total_copies', 'featured')
    list_filter = ('category', 'featured')
    search_fields = ('title', 'author')


@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display = ('book', 'user', 'borrow_date', 'due_date', 'returned_date')
    list_filter = ('returned_date', 'due_date')


admin.site.register(UserProfile)
admin.site.register(WishlistItem)