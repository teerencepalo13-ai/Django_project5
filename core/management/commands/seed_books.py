from io import BytesIO
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont
from core.models import Book, Category

COVER_THEMES = [
    ('#4C1D95', '#DDD6FE', '#FFFFFF', '#A78BFA'),  # Deep royal purple + lavender
    ('#3B0764', '#F3E8FF', '#FFFFFF', '#C084FC'),  # Rich plum + soft lilac
    ('#312E81', '#E0E7FF', '#FFFFFF', '#818CF8'),  # Indigo editorial + periwinkle
    ('#581C87', '#FAE8FF', '#FFFFFF', '#E879F9'),  # Violet + orchid accent
    ('#1E1B4B', '#EDE9FE', '#FFFFFF', '#7C3AED'),  # Midnight violet + electric purple
]


def _load_font(size):
    for font_name in ('arialbd.ttf', 'DejaVuSans-Bold.ttf', 'arial.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(font_name, size=size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    current = ''
    for word in words:
        test = f'{current} {word}'.strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def make_cover_file(title, author, category_name, index=0):
    bg_hex, accent_hex, text_hex, shape_hex = COVER_THEMES[index % len(COVER_THEMES)]
    width, height = 600, 800

    img = Image.new('RGB', (width, height), color=bg_hex)
    draw = ImageDraw.Draw(img)

    # Decorative geometric cover artwork
    draw.rectangle([0, 0, 26, height], fill=shape_hex)  # Book spine accent
    draw.ellipse([360, -90, 690, 240], fill=shape_hex)
    draw.ellipse([-110, 560, 220, 890], outline=accent_hex, width=4)
    draw.rectangle([52, 48, width - 40, height - 48], outline=accent_hex, width=2)

    badge_font = _load_font(20)
    title_font = _load_font(44)
    author_font = _load_font(26)

    # Category label & divider
    draw.text((76, 92), category_name.upper(), fill=accent_hex, font=badge_font)
    draw.line([(76, 132), (240, 132)], fill=accent_hex, width=3)

    # Wrapped book title
    title_lines = _wrap_text(draw, title, title_font, width - 152)
    y = 220
    for line in title_lines[:5]:
        draw.text((76, y), line, fill=text_hex, font=title_font)
        y += 56

    # Author near bottom
    draw.line([(76, 650), (width - 88, 650)], fill=accent_hex, width=2)
    draw.text((76, 676), author, fill=accent_hex, font=author_font)

    buf = BytesIO()
    img.save(buf, format='PNG')
    slug_name = ''.join(ch if ch.isalnum() else '_' for ch in title.lower()).strip('_')[:30]
    return ContentFile(buf.getvalue(), name=f'{slug_name or "book"}_cover.png')


class Command(BaseCommand):
    help = 'Populates the library with initial categories and books'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Regenerate cover images even if a book already has one',
        )

    def handle(self, *args, **options):
        force = options['force']
        categories_data = [
            ('Fiction', 'fiction'),
            ('Self-Help', 'self-help'),
            ('Science', 'science'),
            ('History', 'history'),
            ('Biography', 'biography'),
            ('Technology', 'technology'),
            ('Philosophy', 'philosophy'),
            ('Art & Design', 'art-design'),
            ('Non-Fiction', 'non-fiction'),
        ]
        cats = {}
        for name, slug in categories_data:
            cat, _ = Category.objects.get_or_create(name=name, slug=slug)
            cats[slug] = cat

        books_data = [
            ('The Alchemist', 'Paulo Coelho', 'fiction', True, 'A philosophical novel about a young Andalusian shepherd on a journey to realize his Personal Legend.'),
            ('Atomic Habits', 'James Clear', 'self-help', True, 'An actionable guide to building good habits, breaking bad ones, and mastering tiny behaviors.'),
            ('The 5 AM Club', 'Robin Sharma', 'self-help', True, 'Own your morning and elevate your life through a structured morning routine.'),
            ('Educated', 'Tara Westover', 'biography', True, 'A memoir about a young girl who leaves her survivalist family and goes on to earn a PhD from Cambridge.'),
            ('Rich Dad Poor Dad', 'Robert Kiyosaki', 'non-fiction', False, 'What the rich teach their kids about money that the poor and middle class do not.'),
            ('Brief Answers to the Big Questions', 'Stephen Hawking', 'science', True, 'Stephen Hawking’s final thoughts on the universe’s biggest mysteries.'),
            ('Sapiens: A Brief History of Humankind', 'Yuval Noah Harari', 'history', True, 'A sweeping narrative of human history from the Stone Age to the twenty-first century.'),
            ('Meditations', 'Marcus Aurelius', 'philosophy', True, 'Personal writings of the Roman Emperor on Stoic philosophy and self-discipline.'),
            ('Clean Code', 'Robert C. Martin', 'technology', True, 'A handbook of agile software craftsmanship for writing readable, maintainable code.'),
            ('The Design of Everyday Things', 'Don Norman', 'art-design', True, 'How design serves as the communication between object and user.'),
        ]

        for idx, (title, author, slug, featured, desc) in enumerate(books_data):
            book, _ = Book.objects.get_or_create(
                title=title,
                defaults={
                    'author': author,
                    'category': cats[slug],
                    'featured': featured,
                    'description': desc,
                    'total_copies': 3,
                    'available_copies': 3 if title != 'Rich Dad Poor Dad' else 0,
                }
            )
            if force or not book.cover:
                book.cover.save(
                    f'{slug}_{idx + 1}.png',
                    make_cover_file(title, author, cats[slug].name, idx),
                    save=True,
                )

        self.stdout.write(self.style.SUCCESS('Successfully seeded categories, books, and covers!'))