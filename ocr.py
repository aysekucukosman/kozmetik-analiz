import pytesseract
from PIL import Image, ImageEnhance, ImageFilter

# Windows kurulumu için Tesseract yolu
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


def _preprocess(image_path):
    img = Image.open(image_path)

    # RGBA veya diğer modları RGB'ye çevir
    if img.mode in ('RGBA', 'LA', 'P'):
        background = Image.new('RGB', img.size, (255, 255, 255))
        if img.mode == 'P':
            img = img.convert('RGBA')
        if img.mode in ('RGBA', 'LA'):
            background.paste(img, mask=img.split()[-1])
        else:
            background.paste(img)
        img = background
    elif img.mode != 'RGB':
        img = img.convert('RGB')

    # Gri tonlamaya çevir
    img = img.convert('L')

    # 1) Gürültü giderme: medyan filtre (tuz-biber gürültüsüne karşı etkili)
    img = img.filter(ImageFilter.MedianFilter(size=3))

    # 2) Kontrast iyileştirme
    img = ImageEnhance.Contrast(img).enhance(2.0)

    # 3) Keskinleştirme
    img = img.filter(ImageFilter.SHARPEN)

    return img


def extract_text_from_image(image_path):
    try:
        img = _preprocess(image_path)
        config = '--oem 3 --psm 6'

        # Önce Türkçe + İngilizce dene
        try:
            text = pytesseract.image_to_string(img, lang='tur+eng', config=config)
        except Exception:
            text = pytesseract.image_to_string(img, lang='eng', config=config)

        return text.strip() if text.strip() else "OCR metni okunamadı."
    except Exception as e:
        return f"OCR hatası: {str(e)}"
