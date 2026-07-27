const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const previewSection = document.getElementById('previewSection');
const previewImage = document.getElementById('previewImage');
const loadingSpinner = document.getElementById('loadingSpinner');
const resultsSection = document.getElementById('resultsSection');
const toneCircle = document.getElementById('toneCircle');
const toneInfo = document.getElementById('toneInfo');
const recommendationsText = document.getElementById('recommendationsText');
const shoppingLinks = document.getElementById('shoppingLinks');
const errorToast = document.getElementById('errorToast');
const downloadPdfBtn = document.getElementById('downloadPdfBtn');

uploadArea.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
});

function handleFile(file) {
    const reader = new FileReader();
    reader.onload = (e) => {
        previewImage.src = e.target.result;
        previewSection.style.display = 'block';
        loadingSpinner.style.display = 'block';
    };
    reader.readAsDataURL(file);

    uploadFile(file);
}

function uploadFile(file) {
    const gender = document.querySelector('input[name="gender"]:checked').value;
    const formData = new FormData();
    formData.append('file', file);
    formData.append('gender', gender);

    fetch('/predict', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        loadingSpinner.style.display = 'none';
        if (data.success) {
            showResults(data);
        } else {
            showError(data.error || 'Something went wrong');
        }
    })
    .catch(err => {
        loadingSpinner.style.display = 'none';
        showError('Failed to connect to server');
    });
}

function showResults(data) {
    resultsSection.style.display = 'block';

    toneCircle.style.background = `rgb(${data.rgb.r}, ${data.rgb.g}, ${data.rgb.b})`;
    toneInfo.innerHTML = `<h3>Skin Tone: ${data.skin_tone}</h3><p>RGB: ${data.rgb.r}, ${data.rgb.g}, ${data.rgb.b}</p>`;

    recommendationsText.innerText = data.recommendations;

    shoppingLinks.innerHTML = `
        <a href="${data.shopping_links.shirt}" target="_blank">Shop Shirts</a>
        <a href="${data.shopping_links.pant}" target="_blank">Shop Pants</a>
        <a href="${data.shopping_links.shoes}" target="_blank">Shop Shoes</a>
        <a href="${data.shopping_links.accessories}" target="_blank">Shop Accessories</a>
    `;

    downloadPdfBtn.style.display = 'block';

    resultsSection.scrollIntoView({ behavior: 'smooth' });
}

function showError(message) {
    errorToast.innerText = message;
    errorToast.style.display = 'block';
    setTimeout(() => {
        errorToast.style.display = 'none';
    }, 4000);
}

downloadPdfBtn.addEventListener('click', () => {
    window.location.href = '/download-pdf';
});
