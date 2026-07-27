from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import cv2
import numpy as np
from PIL import Image
import pillow_heif
pillow_heif.register_heif_opener()
import os
from datetime import datetime
from dotenv import load_dotenv
from groq import Groq
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import io

load_dotenv()

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

client = Groq(api_key=os.getenv("GROQ_API_KEY", "placeholder_key"))

face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

LAST_RESULT = {}


def detect_skin_tone(image_path):
    try:
        pil_img = Image.open(image_path).convert('RGB')
        img_array = np.array(pil_img)
        img = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    except Exception as e:
        print("ERROR: Failed to open image:", e)
        return None, None

    if img is None:
        print("ERROR: Image conversion failed for", image_path)
        return None, None

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.1, 4)

    if len(faces) == 0:
        return None, None

    (x, y, w, h) = faces[0]
    face_region = img[y:y + h, x:x + w]

    avg_color = face_region.mean(axis=0).mean(axis=0)
    b, g, r = avg_color

    brightness = (r + g + b) / 3

    if brightness > 200:
        tone = "Fair"
    elif brightness > 160:
        tone = "Medium"
    elif brightness > 120:
        tone = "Olive"
    else:
        tone = "Deep"

    rgb = {"r": int(r), "g": int(g), "b": int(b)}
    return tone, rgb


def build_fallback_text(skin_tone):
    lines = []
    lines.append("DRESS_CODE: Formal, Business, Casual, Party")
    lines.append("SUGGESTED_OUTFIT: A navy blue suit with a white dress shirt for formal events, or a light grey polo with dark jeans for casual outings.")
    lines.append("SHIRT_DETAILS: Color: Light Grey | Type: Polo | Brand: Calvin Klein | Fabric: Cotton")
    lines.append("PANT_DETAILS: Color: Dark Brown | Type: Chinos | Brand: Bonobos | Fabric: Cotton")
    lines.append("SHOES_DETAILS: Color: Tan | Type: Loafers | Brand: Gucci")
    lines.append("HAIRSTYLE: Style: Fade with Pompadour | How-to: Cut sides short, style top with pomade for volume.")
    lines.append("ACCESSORIES: Leather Watch, Silver Necklace, Brown Belt, Sunglasses")
    lines.append("COLOR_PALETTE: Primary: Navy Blue | Secondary: Light Grey | Accent: Tan")
    lines.append("WHY_IT_WORKS: This palette complements a " + skin_tone + " skin tone by creating warm, balanced contrast that enhances natural undertones.")
    lines.append("TREND_NOTE: Oversized blazers and earth-tone palettes are trending this year - consider a relaxed-fit blazer in warm caramel or olive tones to stay on-trend while complementing your skin tone.")
    lines.append("(Note: This is sample data - live AI recommendations will appear once the Groq API key is configured.)")
    return "\n".join(lines)


def get_ai_recommendations(skin_tone, gender):
    prompt = ("You are a professional fashion stylist who stays current with "
              "the latest fashion trends. A " + gender +
              " person has a " + skin_tone +
              " skin tone. Provide detailed styling recommendations including "
              "dress code, outfit, shirt details, pant details, shoes, hairstyle, "
              "accessories, color palette, and why it works. Also include a "
              "TREND_NOTE section mentioning 1-2 current fashion trends "
              "(for this year) that would suit this person, and how to "
              "incorporate them.")

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1200,
            temperature=0.7,
            timeout=90
        )
        return response.choices[0].message.content
    except Exception as e:
        print("Groq API error:", e, "- using fallback sample data")
        return build_fallback_text(skin_tone)


def get_shopping_links(gender, color="Navy Blue"):
    query = color.replace(" ", "+")
    return {
        "shirt": "https://www.myntra.com/shirts?q=" + query,
        "pant": "https://www.myntra.com/trousers?q=" + query,
        "shoes": "https://www.myntra.com/shoes?q=" + query,
        "accessories": "https://www.amazon.in/s?k=fashion+accessories+" + query
    }


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/predict', methods=['POST'])
def predict():
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file uploaded'}), 400

        file = request.files['file']
        gender = request.form.get('gender', 'Male')

        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400

        os.makedirs('static/uploads', exist_ok=True)
        filepath = os.path.join('static/uploads', file.filename)
        file.save(filepath)

        print("Saved file to:", filepath)
        print("File exists:", os.path.exists(filepath))

        skin_tone, rgb = detect_skin_tone(filepath)

        if skin_tone is None:
            return jsonify({'success': False, 'error': 'No face detected in image'}), 400

        recommendations = get_ai_recommendations(skin_tone, gender)

        if recommendations is None:
            return jsonify({'success': False, 'error': 'AI recommendation failed'}), 500

        shopping_links = get_shopping_links(gender)

        result = {
            'success': True,
            'skin_tone': skin_tone,
            'rgb': rgb,
            'gender': gender,
            'recommendations': recommendations,
            'shopping_links': shopping_links,
            'image_path': filepath,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        # store the latest result so /download-pdf can use it
        LAST_RESULT.clear()
        LAST_RESULT.update(result)

        return jsonify(result)

    except Exception as e:
        print("Error:", e)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/download-pdf', methods=['GET'])
def download_pdf():
    if not LAST_RESULT:
        return jsonify({'success': False, 'error': 'No report available yet'}), 400

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                             topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('TitleStyle', parent=styles['Title'],
                                  textColor=colors.HexColor('#d63384'), fontSize=24)
    heading_style = ParagraphStyle('HeadingStyle', parent=styles['Heading2'],
                                    textColor=colors.HexColor('#6f42c1'))
    body_style = styles['BodyText']

    elements = []
    elements.append(Paragraph("Styling AI - Personal Style Report", title_style))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Generated on: " + LAST_RESULT.get('timestamp', ''), body_style))
    elements.append(Spacer(1, 16))

    # Photo
    try:
        img_path = LAST_RESULT.get('image_path')
        pil_img = Image.open(img_path).convert('RGB')
        img_buffer = io.BytesIO()
        pil_img.save(img_buffer, format='JPEG')
        img_buffer.seek(0)
        rl_img = RLImage(img_buffer, width=2.2 * inch, height=2.2 * inch)
        elements.append(rl_img)
        elements.append(Spacer(1, 16))
    except Exception as e:
        print("PDF image error:", e)

    # Skin tone info
    rgb = LAST_RESULT.get('rgb', {})
    elements.append(Paragraph("Skin Tone: " + LAST_RESULT.get('skin_tone', ''), heading_style))
    elements.append(Paragraph(
        "RGB Value: " + str(rgb.get('r', '')) + ", " + str(rgb.get('g', '')) + ", " + str(rgb.get('b', '')),
        body_style))
    elements.append(Paragraph("Gender: " + LAST_RESULT.get('gender', ''), body_style))
    elements.append(Spacer(1, 16))

    # Recommendations
    elements.append(Paragraph("Styling Recommendations", heading_style))
    rec_text = LAST_RESULT.get('recommendations', '')
    for line in rec_text.split("\n"):
        if line.strip():
            elements.append(Paragraph(line.strip(), body_style))
    elements.append(Spacer(1, 16))

    # Shopping links
    elements.append(Paragraph("Shopping Links", heading_style))
    links = LAST_RESULT.get('shopping_links', {})
    for label, url in links.items():
        elements.append(Paragraph(label.capitalize() + ": " + url, body_style))

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name='StyleAI_Report.pdf',
        mimetype='application/pdf'
    )


@app.route('/health')
def health():
    return jsonify({'status': 'running'})


if __name__ == '__main__':
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/uploads', exist_ok=True)
    print("Server running at http://127.0.0.1:5000")
    app.run(debug=True, host='127.0.0.1', port=5000)
