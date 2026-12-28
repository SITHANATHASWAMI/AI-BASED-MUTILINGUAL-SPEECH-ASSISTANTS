/**
 * Document Translation Frontend
 * Handles file upload, OCR, translation, and sharing
 */

let currentFile = null;
let currentDocumentId = null;
let selectedLanguages = new Set();

// Elements
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const selectedFileInfo = document.getElementById('selectedFileInfo');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');
const optionsPanel = document.getElementById('optionsPanel');
const translateButton = document.getElementById('translateButton');
const progressContainer = document.getElementById('progressContainer');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const resultsContainer = document.getElementById('resultsContainer');
const resultsContent = document.getElementById('resultsContent');
const shareModal = document.getElementById('shareModal');
const modalClose = document.getElementById('modalClose');
const modalBody = document.getElementById('modalBody');

// Upload Zone Click
uploadZone.addEventListener('click', () => {
    fileInput.click();
});

// File Input Change
fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) {
        handleFileSelection(file);
    }
});

// Drag and Drop
uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('drag-over');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('drag-over');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('drag-over');
    
    const file = e.dataTransfer.files[0];
    if (file) {
        handleFileSelection(file);
    }
});

// Handle File Selection
function handleFileSelection(file) {
    // Validate file size (10MB limit)
    if (file.size > 10 * 1024 * 1024) {
        alert('File size exceeds 10MB limit. Please choose a smaller file.');
        return;
    }
    
    // Validate file type
    const validExtensions = ['jpg', 'jpeg', 'png', 'webp', 'gif', 'bmp', 'pdf', 'txt', 'docx'];
    const ext = file.name.split('.').pop().toLowerCase();
    if (!validExtensions.includes(ext)) {
        alert('Unsupported file format. Please upload an image, PDF, or document.');
        return;
    }
    
    currentFile = file;
    
    // Display file info
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    selectedFileInfo.style.display = 'block';
    optionsPanel.style.display = 'block';
    
    // Reset previous results
    resultsContainer.style.display = 'none';
    progressContainer.style.display = 'none';
}

// Language Selector
document.getElementById('languageSelector').addEventListener('click', (e) => {
    if (e.target.classList.contains('lang-chip')) {
        const lang = e.target.dataset.lang;
        
        if (selectedLanguages.has(lang)) {
            selectedLanguages.delete(lang);
            e.target.classList.remove('selected');
        } else {
            selectedLanguages.add(lang);
            e.target.classList.add('selected');
        }
    }
});

// Translate Button
translateButton.addEventListener('click', async () => {
    if (!currentFile) {
        alert('Please select a file first.');
        return;
    }
    
    if (selectedLanguages.size === 0) {
        alert('Please select at least one target language.');
        return;
    }
    
    // Get selected formats
    const formats = [];
    if (document.getElementById('formatPDF').checked) formats.push('pdf');
    if (document.getElementById('formatDOCX').checked) formats.push('docx');
    if (document.getElementById('formatTXT').checked) formats.push('txt');
    
    if (formats.length === 0) {
        alert('Please select at least one output format.');
        return;
    }
    
    // Prepare form data
    const formData = new FormData();
    formData.append('file', currentFile);
    formData.append('target_languages', Array.from(selectedLanguages).join(','));
    formData.append('source_language', document.getElementById('sourceLanguage').value);
    formData.append('preserve_layout', document.getElementById('preserveLayout').checked);
    formData.append('ocr_engine', 'gemini');
    formData.append('output_formats', formats.join(','));
    
    // Show progress
    progressContainer.style.display = 'block';
    resultsContainer.style.display = 'none';
    translateButton.disabled = true;
    
    updateProgress(10, 'Uploading document...');
    
    try {
        // Upload and translate
        const response = await fetch('/api/document/upload', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (!result.success) {
            throw new Error(result.error || 'Translation failed');
        }
        
        currentDocumentId = result.document_id;
        
        // Simulate progress for OCR and translation
        await simulateProgress();
        
        // Display results
        displayResults(result);
        
    } catch (error) {
        alert('Error: ' + error.message);
        progressContainer.style.display = 'none';
    } finally {
        translateButton.disabled = false;
    }
});

// Update Progress
function updateProgress(percent, text) {
    progressFill.style.width = percent + '%';
    progressText.textContent = text;
}

// Simulate Progress
async function simulateProgress() {
    updateProgress(30, 'Extracting text from document...');
    await sleep(1000);
    
    updateProgress(50, 'Detecting language...');
    await sleep(500);
    
    updateProgress(70, 'Translating content...');
    await sleep(1500);
    
    updateProgress(90, 'Generating output files...');
    await sleep(500);
    
    updateProgress(100, 'Complete!');
}

// Display Results
function displayResults(result) {
    progressContainer.style.display = 'none';
    resultsContainer.style.display = 'block';
    
    let html = `
        <div class="result-card">
            <h4 style="color: #4a90e2; margin-bottom: 10px;">📋 Document Information</h4>
            <p><strong>Filename:</strong> ${result.original_filename}</p>
            <p><strong>Type:</strong> ${result.file_type.toUpperCase()}</p>
            <p><strong>Size:</strong> ${formatFileSize(result.file_size_bytes)}</p>
            <p><strong>Pages:</strong> ${result.page_count}</p>
            <p><strong>Words:</strong> ${result.word_count}</p>
            <p><strong>OCR Confidence:</strong> ${(result.ocr_confidence * 100).toFixed(1)}%</p>
        </div>
    `;
    
    // Translation results
    result.translations.forEach((trans, index) => {
        if (trans.success) {
            const langName = getLanguageName(trans.language);
            html += `
                <div class="result-card">
                    <h4 style="color: #667eea; margin-bottom: 15px;">
                        🌐 ${langName} Translation
                    </h4>
                    <p><strong>Words:</strong> ${trans.word_count || 0}</p>
                    <div class="download-links">
            `;
            
            trans.files.forEach(file => {
                const icon = getFormatIcon(file.format);
                html += `
                    <a href="${file.url}" class="download-btn" download>
                        ${icon} Download ${file.format.toUpperCase()}
                    </a>
                `;
            });
            
            html += `
                    </div>
                </div>
            `;
        }
    });
    
    resultsContent.innerHTML = html;
}

// Share Buttons
document.getElementById('shareEmail').addEventListener('click', () => {
    openShareModal('email');
});

document.getElementById('shareWhatsApp').addEventListener('click', async () => {
    await shareVia('whatsapp');
});

document.getElementById('shareLink').addEventListener('click', async () => {
    await shareVia('link');
});

document.getElementById('shareQR').addEventListener('click', async () => {
    await shareVia('qr');
});

// Open Share Modal
function openShareModal(method) {
    let content = '';
    
    if (method === 'email') {
        content = `
            <h3 style="color: #fff; margin-bottom: 20px;">Email Document</h3>
            <input type="email" id="emailRecipient" placeholder="Enter recipient email" 
                   style="width: 100%; padding: 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.2); 
                          background: rgba(0,0,0,0.3); color: #fff; margin-bottom: 15px;">
            <button onclick="sendEmail()" style="width: 100%; padding: 12px; border-radius: 8px; 
                    background: #ea4335; color: white; border: none; cursor: pointer; font-weight: 500;">
                Send Email
            </button>
        `;
    }
    
    modalBody.innerHTML = content;
    shareModal.style.display = 'flex';
}

// Share Via Method
async function shareVia(method) {
    if (!currentDocumentId) {
        alert('No document to share');
        return;
    }
    
    try {
        const response = await fetch(`/api/document/${currentDocumentId}/share`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                method: method,
                expires_in_hours: 72,
                language_code: 'en-IN',
                include_original: false
            })
        });
        
        const result = await response.json();
        
        if (!result.success) {
            throw new Error('Share failed');
        }
        
        // Handle different share methods
        if (method === 'whatsapp') {
            if (result.whatsapp_url) {
                window.open(result.whatsapp_url, '_blank');
            } else {
                alert('Share link: ' + result.share_url);
            }
        } else if (method === 'link') {
            navigator.clipboard.writeText(result.share_url);
            alert('Link copied to clipboard!\n\n' + result.share_url);
        } else if (method === 'qr') {
            showQRCode(result.qr_code_url, result.share_url);
        }
        
    } catch (error) {
        alert('Error sharing: ' + error.message);
    }
}

// Show QR Code
function showQRCode(qrUrl, shareUrl) {
    const content = `
        <h3 style="color: #fff; margin-bottom: 20px; text-align: center;">📲 Scan QR Code</h3>
        <div style="text-align: center;">
            <img src="${qrUrl}" style="max-width: 300px; border-radius: 10px;" alt="QR Code">
            <p style="color: rgba(255,255,255,0.7); margin-top: 15px; font-size: 14px;">
                Scan with your phone to access the document
            </p>
            <p style="color: rgba(255,255,255,0.5); margin-top: 10px; font-size: 12px; word-break: break-all;">
                ${shareUrl}
            </p>
        </div>
    `;
    
    modalBody.innerHTML = content;
    shareModal.style.display = 'flex';
}

// Modal Close
modalClose.addEventListener('click', () => {
    shareModal.style.display = 'none';
});

shareModal.addEventListener('click', (e) => {
    if (e.target === shareModal) {
        shareModal.style.display = 'none';
    }
});

// Utility Functions
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function getLanguageName(code) {
    const names = {
        'en-IN': 'English (India)',
        'hi-IN': 'Hindi',
        'ta-IN': 'Tamil',
        'te-IN': 'Telugu',
        'kn-IN': 'Kannada',
        'bn-IN': 'Bengali',
        'es-ES': 'Spanish',
        'fr-FR': 'French',
        'de-DE': 'German',
        'ar-SA': 'Arabic'
    };
    return names[code] || code;
}

function getFormatIcon(format) {
    const icons = {
        'pdf': '📄',
        'docx': '📝',
        'txt': '📃'
    };
    return icons[format] || '📄';
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Global function for email sending
window.sendEmail = async function() {
    const email = document.getElementById('emailRecipient').value;
    if (!email) {
        alert('Please enter recipient email');
        return;
    }
    
    try {
        const response = await fetch(`/api/document/${currentDocumentId}/share`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                method: 'email',
                recipient: email,
                expires_in_hours: 72,
                language_code: 'en-IN',
                include_original: false
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            alert('Email sent successfully to ' + email);
            shareModal.style.display = 'none';
        } else {
            alert('Failed to send email');
        }
    } catch (error) {
        alert('Error: ' + error.message);
    }
}
