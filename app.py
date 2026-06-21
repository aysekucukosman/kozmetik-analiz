import os
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from database import init_db, save_analysis, get_all_analyses, get_analysis_by_id, delete_analysis
from ocr import extract_text_from_image
from analyzer import analyze_ingredients

app = Flask(__name__)
app.secret_key = 'tubitak2209_kozmetik_gizli_anahtar_2024'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'tiff', 'webp', 'gif'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

with app.app_context():
    init_db()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _score_meta(score):
    if score >= 80:
        return "Güvenli", "#27ae60", "score-excellent", "fas fa-shield-alt"
    if score >= 60:
        return "İyi", "#2ecc71", "score-good", "fas fa-thumbs-up"
    if score >= 40:
        return "Dikkatli Kullanın", "#f39c12", "score-caution", "fas fa-exclamation-triangle"
    return "Riskli", "#e74c3c", "score-danger", "fas fa-exclamation-circle"


@app.route('/')
def karsilama():
    return render_template('karsilama.html')


@app.route('/anasayfa')
def anasayfa():
    return render_template('anasayfa.html')


@app.route('/analiz', methods=['POST'])
def analiz():
    if 'dosya' not in request.files:
        flash('Lütfen bir fotoğraf seçin.', 'danger')
        return redirect(url_for('anasayfa'))

    file = request.files['dosya']

    if file.filename == '':
        flash('Lütfen bir fotoğraf seçin.', 'danger')
        return redirect(url_for('anasayfa'))

    if not allowed_file(file.filename):
        flash('Geçersiz dosya türü. PNG, JPG veya JPEG yükleyin.', 'danger')
        return redirect(url_for('anasayfa'))

    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        ocr_text = extract_text_from_image(filepath)
        result = analyze_ingredients(ocr_text)
        analysis_id = save_analysis(filename, ocr_text, result)

        return redirect(url_for('sonuc', id=analysis_id))

    except Exception as e:
        flash(f'Analiz sırasında hata oluştu: {e}', 'danger')
        return redirect(url_for('anasayfa'))


@app.route('/sonuc/<int:id>')
def sonuc(id):
    analysis = get_analysis_by_id(id)
    if not analysis:
        flash('Analiz bulunamadı.', 'danger')
        return redirect(url_for('anasayfa'))

    ingredients = analysis.get('ingredients', [])
    guvenli_count = sum(1 for i in ingredients if i.get('risk_level') == 'güvenli')
    dikkatli_count = sum(1 for i in ingredients if i.get('risk_level') == 'dikkatli kullan')
    riskli_count = sum(1 for i in ingredients if i.get('risk_level') == 'riskli')

    score_label, score_color, score_class, score_icon = _score_meta(analysis['safety_score'])

    return render_template(
        'index.html',
        analysis=analysis,
        guvenli_count=guvenli_count,
        dikkatli_count=dikkatli_count,
        riskli_count=riskli_count,
        score_label=score_label,
        score_color=score_color,
        score_class=score_class,
        score_icon=score_icon,
    )


@app.route('/istatistik')
def istatistik():
    analyses = get_all_analyses()
    total = len(analyses)
    avg_score = round(sum(a['safety_score'] for a in analyses) / total, 1) if total else 0
    safe_count = sum(1 for a in analyses if a['safety_score'] >= 80)
    risky_count = sum(1 for a in analyses if a['safety_score'] < 40)

    return render_template(
        'istatistik.html',
        analyses=analyses,
        total=total,
        avg_score=avg_score,
        safe_count=safe_count,
        risky_count=risky_count,
    )


@app.route('/analiz-sil/<int:id>', methods=['POST'])
def analiz_sil(id):
    if delete_analysis(id):
        flash('Analiz başarıyla silindi.', 'success')
    else:
        flash('Analiz bulunamadı.', 'danger')
    return redirect(url_for('istatistik'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
