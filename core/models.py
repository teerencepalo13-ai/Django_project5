from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
import uuid

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name

    @property
    def book_count(self):
        return self.books.count()

class Book(models.Model):
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='books')
    cover = models.ImageField(upload_to='covers/', blank=True, null=True)
    total_copies = models.PositiveIntegerField(default=3)
    available_copies = models.PositiveIntegerField(default=3)
    description = models.TextField(blank=True)
    featured = models.BooleanField(default=False)

    def __str__(self):
        return self.title

    @property
    def is_available(self):
        return self.available_copies > 0

class UserProfile(models.Model):
    MEMBERSHIP_CHOICES = [
        ('Standard Reader', 'Standard Reader'),
        ('Premium Reader', 'Premium Reader'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    member_id = models.CharField(max_length=20, unique=True, editable=False)
    membership_type = models.CharField(max_length=50, choices=MEMBERSHIP_CHOICES, default='Premium Reader')
    phone_number = models.CharField(max_length=30, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    street_address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state_province = models.CharField(max_length=100, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)

    def save(self, *args, **kwargs):
        if not self.member_id:
            year = timezone.now().year
            short_code = str(uuid.uuid4().int)[:5]
            self.member_id = f"LIB-{year}-{short_code}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username} ({self.member_id})"

class BorrowRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='borrowed_books')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='borrow_records')
    borrow_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    returned_date = models.DateField(blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.due_date:
            self.due_date = self.borrow_date + timedelta(days=14)
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        if self.returned_date:
            return False
        return timezone.now().date() > self.due_date

class WishlistItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist')
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'book')