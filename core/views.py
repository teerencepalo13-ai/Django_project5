import re
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, update_session_auth_hash
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from .models import Book, Category, UserProfile, BorrowRecord, WishlistItem


COVER_ALIASES = {
    'alchemist': ('Nightbooks', 'J.A. White'),
    'housemaid': ('Nightbooks', 'J.A. White'),
    'nightbooks': ('Nightbooks', 'J.A. White'),
    'rich dad': ('Everything Is F*cked', 'Mark Manson'),
    'everything is f': ('Everything Is F*cked', 'Mark Manson'),
    'idiot': ('The Subtle Art of Not Giving a F*ck', 'Mark Manson'),
    'subtle art': ('The Subtle Art of Not Giving a F*ck', 'Mark Manson'),
    'atomic': ('The Let Them Theory', 'Mel Robbins'),
    'let them': ('The Let Them Theory', 'Mel Robbins'),
    '5 am': ('Thinking, Fast and Slow', 'Daniel Kahneman'),
    'thinking, fast': ('Thinking, Fast and Slow', 'Daniel Kahneman'),
    'educated': ('Educated', 'Tara Westover'),
    'brief history': ('A Brief History of Time', 'Stephen Hawking'),
    'laws of human nature': ('The Laws of Human Nature', 'Robert Greene'),
    'big nine': ('The Big Nine', 'Amy Webb'),
    'thousand pieces of you': ('A Thousand Pieces of You', 'Claudia Gray'),
}


def _normalize_text(value: str) -> str:
    cleaned = re.sub(r'[^a-z0-9\s*]+', ' ', (value or '').lower())
    return re.sub(r'\s+', ' ', cleaned).strip()


def get_display_book_info(book) -> tuple[str, str]:
    db_title = getattr(book, 'title', '') or ''
    db_author = getattr(book, 'author', '') or ''
    title_lower = db_title.lower()
    cat_lower = (
        book.category.name.lower()
        if getattr(book, 'category', None) and getattr(book, 'category', None).name
        else ''
    )

    for key, (mapped_title, mapped_author) in COVER_ALIASES.items():
        if key in title_lower:
            return mapped_title, mapped_author

    if 'educated' in title_lower or 'biography' in cat_lower or 'memoir' in cat_lower:
        return 'Educated', 'Tara Westover'
    if 'history' in cat_lower:
        return 'A Brief History of Time', 'Stephen Hawking'
    if 'philosophy' in cat_lower:
        return 'The Laws of Human Nature', 'Robert Greene'
    if 'technology' in cat_lower or 'tech' in cat_lower:
        return 'The Big Nine', 'Amy Webb'
    if 'art' in cat_lower or 'design' in cat_lower:
        return 'A Thousand Pieces of You', 'Claudia Gray'

    return db_title, db_author


def _matches_book_query(book, q_lower: str) -> bool:
    q_norm = _normalize_text(q_lower)
    if not q_norm:
        return True

    db_title_norm = _normalize_text(book.title)
    db_author_norm = _normalize_text(book.author)
    cat_name_norm = _normalize_text(book.category.name if getattr(book, 'category', None) else '')
    display_title_norm = _normalize_text(get_display_book_info(book)[0])
    display_author_norm = _normalize_text(get_display_book_info(book)[1])

    if (
        q_norm in db_title_norm
        or q_norm in db_author_norm
        or q_norm in cat_name_norm
        or q_norm in display_title_norm
        or q_norm in display_author_norm
    ):
        return True

    for key, (mapped_title, mapped_author) in COVER_ALIASES.items():
        key_norm = _normalize_text(key)
        mapped_title_norm = _normalize_text(mapped_title)
        mapped_author_norm = _normalize_text(mapped_author)

        book_matches_alias = key_norm in db_title_norm
        query_matches_mapped = (q_norm in mapped_title_norm) or (q_norm in mapped_author_norm)

        if book_matches_alias and query_matches_mapped:
            return True

    return False


def is_staff_user(user):
    return user.is_authenticated and user.is_staff


# --- PUBLIC PAGES ---
def home_view(request):
    featured_books = Book.objects.select_related('category').filter(featured=True).order_by('id')[:5]
    if not featured_books.exists():
        featured_books = Book.objects.select_related('category').order_by('id')[:5]
    return render(request, 'library/public/home.html', {'featured_books': featured_books})


def books_view(request):
    query = request.GET.get('q', '').strip()
    cat_slug = request.GET.get('category', '').strip()
    books_qs = Book.objects.select_related('category').order_by('id')

    if cat_slug:
        books_qs = books_qs.filter(category__slug=cat_slug)

    if query:
        q_lower = query.lower()
        books_list = [b for b in books_qs if _matches_book_query(b, q_lower)]
    else:
        books_list = list(books_qs)

    paginator = Paginator(books_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'library/public/books.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_category': cat_slug,
    })


def categories_view(request):
    categories = Category.objects.all().order_by('name')
    return render(request, 'library/public/categories.html', {'categories': categories})


def about_view(request):
    return render(request, 'library/public/about.html')


def contact_view(request):
    if request.method == 'POST':
        messages.success(request, "Your message has been sent to our library team!")
        return redirect('contact')
    return render(request, 'library/public/contact.html')


# --- AUTHENTICATION ---
def login_view(request):
    if request.user.is_authenticated:
        return redirect('admin_dashboard' if request.user.is_staff else 'dashboard')

    if request.method == 'POST':
        identifier = (request.POST.get('username') or request.POST.get('email') or '').strip()
        password = request.POST.get('password', '')
        next_url = request.POST.get('next') or request.GET.get('next')

        user = authenticate(request, username=identifier, password=password)
        if user is None and '@' in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                user = authenticate(request, username=matched_user.username, password=password)

        if user is not None:
            login(request, user)
            if user.is_staff:
                return redirect('admin_dashboard')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('dashboard')

        messages.error(request, "Invalid email or password.")

    return render(request, 'library/auth/login.html')


def signup_view(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('signup')
        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account with this email already exists.")
            return redirect('signup')

        parts = full_name.split(' ', 1)
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=parts[0],
            last_name=parts[1] if len(parts) > 1 else ''
        )
        UserProfile.objects.get_or_create(user=user)
        login(request, user)
        return redirect('dashboard')
    return render(request, 'library/auth/signup.html')


# --- USER DASHBOARD ---
@login_required
def dashboard_overview(request):
    if request.user.is_staff:
        return redirect('admin_dashboard')

    active_borrows = BorrowRecord.objects.filter(
        user=request.user,
        returned_date__isnull=True,
    ).select_related('book', 'book__category').order_by('-id')
    wishlist_count = WishlistItem.objects.filter(user=request.user).count()
    overdue_count = sum(1 for b in active_borrows if b.is_overdue)

    return render(request, 'library/dashboard/overview.html', {
        'borrowed_count': active_borrows.count(),
        'wishlist_count': wishlist_count,
        'overdue_count': overdue_count,
        'recent_borrows': active_borrows[:5],
    })


@login_required
def my_borrowed_books(request):
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all')
    borrows_qs = BorrowRecord.objects.filter(
        user=request.user,
        returned_date__isnull=True,
    ).select_related('book', 'book__category').order_by('-id')

    borrows = list(borrows_qs)
    if query:
        q_lower = query.lower()
        borrows = [b for b in borrows if _matches_book_query(b.book, q_lower)]
    if status_filter == 'overdue':
        borrows = [b for b in borrows if b.is_overdue]
    elif status_filter == 'ontime':
        borrows = [b for b in borrows if not b.is_overdue]

    return render(request, 'library/dashboard/borrowed.html', {
        'borrows': borrows,
        'query': query,
        'status_filter': status_filter,
    })


@login_required
def my_wishlist(request):
    query = request.GET.get('q', '').strip()
    items_qs = WishlistItem.objects.filter(user=request.user).select_related('book', 'book__category').order_by('-id')
    items = list(items_qs)
    if query:
        q_lower = query.lower()
        items = [item for item in items if _matches_book_query(item.book, q_lower)]
    return render(request, 'library/dashboard/wishlist.html', {'items': items, 'query': query})


@login_required
def profile_information(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').split(' ', 1)
        request.user.first_name = full_name[0]
        request.user.last_name = full_name[1] if len(full_name) > 1 else ''
        request.user.email = request.POST.get('email', request.user.email)
        request.user.save()

        profile.phone_number = request.POST.get('phone_number', '')
        profile.street_address = request.POST.get('street_address', '')
        profile.city = request.POST.get('city', '')
        profile.state_province = request.POST.get('state_province', '')
        profile.zip_code = request.POST.get('zip_code', '')
        if request.FILES.get('avatar'):
            profile.avatar = request.FILES['avatar']
        profile.save()
        messages.success(request, "Profile updated successfully.")
        return redirect('profile_info')

    return render(request, 'library/dashboard/profile.html', {'profile': profile})


@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Password updated successfully.")
            return redirect('change_password')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'library/dashboard/change_password.html', {'form': form})


# --- ADMIN / STAFF DASHBOARD ---
@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_dashboard(request):
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all')

    records_qs = BorrowRecord.objects.select_related('user', 'book', 'book__category').order_by('-id')
    records_list = list(records_qs)

    profiles_by_user = {p.user_id: p for p in UserProfile.objects.all()}
    users_list = list(User.objects.all().order_by('-date_joined', '-id'))

    if query:
        q_lower = query.lower()
        records_list = [
            rec for rec in records_list
            if q_lower in (rec.user.username or '').lower()
            or q_lower in (rec.user.email or '').lower()
            or q_lower in (rec.user.get_full_name() or '').lower()
            or q_lower in getattr(profiles_by_user.get(rec.user_id), 'member_id', '').lower()
            or _matches_book_query(rec.book, q_lower)
        ]
        users_list = [
            u for u in users_list
            if q_lower in (u.username or '').lower()
            or q_lower in (u.email or '').lower()
            or q_lower in (u.get_full_name() or '').lower()
            or q_lower in getattr(profiles_by_user.get(u.id), 'member_id', '').lower()
        ]

    registered_users = []
    for u in users_list:
        profile = profiles_by_user.get(u.id)
        registered_users.append({
            'user': u,
            'member_id': getattr(profile, 'member_id', f'USR-{u.id:05d}'),
            'role': 'Staff' if u.is_staff else 'Member',
            'joined': u.date_joined,
        })

    all_records = list(BorrowRecord.objects.select_related('user', 'book'))
    active_count = sum(1 for r in all_records if r.returned_date is None and not r.is_overdue)
    overdue_count = sum(1 for r in all_records if r.returned_date is None and r.is_overdue)
    returned_count = sum(1 for r in all_records if r.returned_date is not None)

    enriched_records = []
    for rec in records_list:
        overdue = rec.returned_date is None and rec.is_overdue
        if status_filter == 'active' and (rec.returned_date is not None or overdue):
            continue
        if status_filter == 'overdue' and not overdue:
            continue
        if status_filter == 'returned' and rec.returned_date is None:
            continue

        profile = profiles_by_user.get(rec.user_id)
        enriched_records.append({
            'record': rec,
            'member_id': getattr(profile, 'member_id', f'USR-{rec.user.id:05d}'),
            'is_overdue': overdue,
        })

    return render(request, 'Library/dashboard/admin_dashboard.html', {
        'enriched_records': enriched_records,
        'registered_users': registered_users,
        'total_users': User.objects.count(),
        'query': query,
        'status_filter': status_filter,
        'total_books': Book.objects.count(),
        'total_categories': Category.objects.count(),
        'active_count': active_count,
        'overdue_count': overdue_count,
        'returned_count': returned_count,
    })


@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_manage_books(request):
    categories = Category.objects.all().order_by('name')
    query = request.GET.get('q', '').strip()

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        author = request.POST.get('author', '').strip()
        category_id = request.POST.get('category')
        raw_copies = request.POST.get('total_copies') or request.POST.get('available_copies') or 1
        total_copies = int(raw_copies)
        featured = bool(request.POST.get('featured'))
        description = request.POST.get('description', '').strip()
        cover_image = request.FILES.get('cover_image')

        if not title or not author:
            messages.error(request, "Book title and author are required.")
            return redirect('admin_manage_books')

        category = Category.objects.filter(id=category_id).first() if category_id else None
        copies = max(0, total_copies)

        book_kwargs = {
            'title': title,
            'author': author,
            'category': category,
            'total_copies': max(1, copies),
            'available_copies': copies,
            'featured': featured,
        }
        if hasattr(Book, 'description'):
            book_kwargs['description'] = description
        if cover_image and hasattr(Book, 'cover_image'):
            book_kwargs['cover_image'] = cover_image

        Book.objects.create(**book_kwargs)
        messages.success(request, f"Added '{title}' by {author} to the catalog.")
        return redirect('admin_manage_books')

    books_qs = Book.objects.select_related('category').order_by('id')
    books = list(books_qs)
    if query:
        q_lower = query.lower()
        books = [b for b in books if _matches_book_query(b, q_lower)]

    return render(request, 'Library/dashboard/manage_books.html', {
        'categories': categories,
        'books': books,
        'query': query,
    })


@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_add_copies(request, book_id):
    if request.method == 'POST':
        book = get_object_or_404(Book, id=book_id)
        try:
            delta = int(request.POST.get('copies_to_add') or 1)
        except (TypeError, ValueError):
            delta = 1

        if delta < 1:
            messages.error(request, "Enter at least 1 copy to add.")
            return redirect('admin_manage_books')

        book.total_copies += delta
        book.available_copies += delta
        book.save(update_fields=['total_copies', 'available_copies'])

        display_title, _ = get_display_book_info(book)
        messages.success(
            request,
            f"Added {delta} copy/copies to '{display_title}' ({book.available_copies} available / {book.total_copies} total)."
        )
    return redirect('admin_manage_books')


@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_delete_book(request, book_id):
    if request.method == 'POST':
        book = get_object_or_404(Book, id=book_id)
        display_title, _ = get_display_book_info(book)
        book.delete()
        messages.success(request, f"Removed '{display_title}' from the catalog.")
    return redirect('admin_manage_books')


@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_delete_user(request, user_id):
    if request.method == 'POST':
        target_user = get_object_or_404(User, id=user_id)
        if target_user.id == request.user.id:
            messages.error(request, "You cannot remove your own currently logged-in account.")
            return redirect('admin_dashboard')

        active_loans = list(
            BorrowRecord.objects.filter(
                user=target_user,
                returned_date__isnull=True,
            ).select_related('book', 'book__category')
        )
        display_name = target_user.get_full_name() or target_user.email or target_user.username

        if active_loans:
            borrowed_titles = ", ".join(get_display_book_info(loan.book)[0] for loan in active_loans)
            messages.error(
                request,
                f"Cannot remove '{display_name}' while they have active borrowed book(s): {borrowed_titles}."
            )
            return redirect('admin_dashboard')

        target_user.delete()
        messages.success(request, f"Removed user '{display_name}'.")
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_staff_user, login_url='/login/')
def admin_mark_returned(request, record_id):
    if request.method == 'POST':
        record = get_object_or_404(BorrowRecord, id=record_id)
        if record.returned_date is None:
            record.returned_date = timezone.now().date()
            record.save(update_fields=['returned_date'])

            book = record.book
            book.available_copies = min(book.total_copies, book.available_copies + 1)
            book.save(update_fields=['available_copies'])

            display_title, _ = get_display_book_info(book)
            messages.success(
                request,
                f"Marked '{display_title}' as returned by {record.user.get_full_name() or record.user.username}."
            )
    return redirect('admin_dashboard')


# --- ACTIONS ---
@login_required
def borrow_book(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    display_title, _ = get_display_book_info(book)
    already_borrowed = BorrowRecord.objects.filter(
        user=request.user,
        book=book,
        returned_date__isnull=True,
    ).exists()
    if already_borrowed:
        messages.info(request, f"You already have an active loan for '{display_title}'.")
        return redirect('my_borrowed')

    if book.available_copies > 0:
        BorrowRecord.objects.create(user=request.user, book=book)
        book.available_copies -= 1
        book.save(update_fields=['available_copies'])
        WishlistItem.objects.filter(user=request.user, book=book).delete()
        messages.success(request, f"You have borrowed '{display_title}'.")
    else:
        messages.error(request, f"Sorry, '{display_title}' currently has no available copies.")
    return redirect('my_borrowed')


@login_required
def return_book(request, record_id):
    if request.method == 'POST':
        record = get_object_or_404(BorrowRecord, id=record_id, user=request.user)
        if record.returned_date is None:
            record.returned_date = timezone.now().date()
            record.save(update_fields=['returned_date'])

            book = record.book
            book.available_copies = min(book.total_copies, book.available_copies + 1)
            book.save(update_fields=['available_copies'])

            display_title, _ = get_display_book_info(book)
            messages.success(request, f"You have returned '{display_title}'.")
    return redirect('my_borrowed')


@login_required
def toggle_wishlist(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    item, created = WishlistItem.objects.get_or_create(user=request.user, book=book)
    if not created:
        item.delete()
    return redirect(request.META.get('HTTP_REFERER', 'books'))