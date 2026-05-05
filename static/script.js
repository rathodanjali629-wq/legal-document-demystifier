// =============================================
// LEGAL DOCUMENT DEMYSTIFIER - script.js
// Features: Canvas Signature, Typed Signature,
//           Browser Reminder Notifications
// =============================================

document.addEventListener('DOMContentLoaded', function () {

    // ---- Elements ----
    const actionCards    = document.querySelectorAll('.action-card');
    const actionRadios   = document.querySelectorAll('input[name="action"]');
    const questionInput  = document.getElementById('questionInput');
    const signerInput    = document.getElementById('signerInput');
    const submitBtn      = document.getElementById('submitBtn');
    const submitText     = document.getElementById('submitText');
    const loadingSpinner = document.getElementById('loadingSpinner');
    const uploadForm     = document.getElementById('uploadForm');
    const reminderInput  = document.getElementById('reminder_time');
    const reminderStatus = document.getElementById('reminderStatus');
    const reminderStatusText = document.getElementById('reminderStatusText');

    // =============================================
    // ACTION CARD SELECTION
    // =============================================
    actionCards.forEach(card => {
        card.addEventListener('click', function () {
            const action = this.dataset.action;

            // Deselect all cards
            actionCards.forEach(c => c.classList.remove('selected'));
            this.classList.add('selected');

            // Check corresponding radio
            const radio = document.getElementById(action);
            if (radio) radio.checked = true;

            // Hide all conditional sections
            if (questionInput) questionInput.style.display = 'none';
            if (signerInput)   signerInput.style.display   = 'none';

            // Remove required from hidden inputs
            const qText = document.getElementById('question_text');
            if (qText) qText.required = false;

            // Show relevant section
            if (action === 'question' && questionInput) {
                questionInput.style.display = 'block';
                if (qText) qText.required = true;
            } else if (action === 'sign' && signerInput) {
                signerInput.style.display = 'block';
                initCanvas(); // Initialize canvas when shown
            }

            updateSubmitText(action);
        });
    });

    // Radio change fallback
    actionRadios.forEach(radio => {
        radio.addEventListener('change', function () {
            if (this.checked) {
                const card = document.querySelector(`[data-action="${this.value}"]`);
                if (card) card.click();
            }
        });
    });

    function updateSubmitText(action) {
        const labels = {
            simplify:  'Simplify Document',
            summarize: 'Summarize Document',
            question:  'Get Answer',
            sign:      'Sign & Download PDF'
        };
        if (submitText) submitText.textContent = labels[action] || 'Process Document';
    }

    // =============================================
    // FORM SUBMIT — inject signature data before submit
    // =============================================
    if (uploadForm) {
        uploadForm.addEventListener('submit', function (e) {
            const signRadio = document.getElementById('sign');
            if (signRadio && signRadio.checked) {
                const sigData = captureSignatureData();
                if (!sigData) {
                    e.preventDefault();
                    alert('Please draw or type your signature before submitting.');
                    return;
                }
                document.getElementById('signature_data').value = sigData;

                // Also set signer name from typed input if in type mode
                const typedText = document.getElementById('typedSignatureText');
                if (typedText && typedText.value.trim()) {
                    document.getElementById('signer_name').value = typedText.value.trim();
                } else {
                    document.getElementById('signer_name').value = 'Signed User';
                }
            }

            // Show loading spinner
            if (loadingSpinner) loadingSpinner.classList.remove('d-none');
            if (submitBtn) submitBtn.classList.add('loading');

            // Schedule browser reminder if set
            scheduleReminder();
        });
    }

    // =============================================
    // BROWSER REMINDER NOTIFICATION
    // =============================================
    if (reminderInput) {
        reminderInput.addEventListener('change', function () {
            const val = this.value;
            if (!val) {
                if (reminderStatus) reminderStatus.style.display = 'none';
                return;
            }

            const reminderDate = new Date(val);
            const now = new Date();

            if (reminderDate <= now) {
                alert('Please choose a future date and time for the reminder.');
                this.value = '';
                return;
            }

            // Request notification permission
            if ('Notification' in window) {
                Notification.requestPermission().then(permission => {
                    if (permission === 'granted') {
                        if (reminderStatus) reminderStatus.style.display = 'block';
                        if (reminderStatusText) {
                            const formattedDate = reminderDate.toLocaleString('en-IN', {
                                day: '2-digit', month: 'short', year: 'numeric',
                                hour: '2-digit', minute: '2-digit'
                            });
                            reminderStatusText.textContent = `Reminder set for ${formattedDate}`;
                        }
                    } else {
                        alert('Notification permission denied. Please allow notifications in browser settings.');
                        this.value = '';
                    }
                });
            } else {
                alert('Your browser does not support notifications. Reminder cannot be set.');
                this.value = '';
            }
        });
    }

    function scheduleReminder() {
        const reminderVal = document.getElementById('reminder_time')?.value;
        if (!reminderVal) return;

        const reminderDate = new Date(reminderVal);
        const now = new Date();
        const delay = reminderDate - now;

        if (delay <= 0) return;
        if (!('Notification' in window)) return;
        if (Notification.permission !== 'granted') return;

        const filename = document.getElementById('file')?.files[0]?.name || 'your document';

        // Store reminder in localStorage so it survives page reload
        const reminders = JSON.parse(localStorage.getItem('legalReminders') || '[]');
        reminders.push({
            time: reminderDate.toISOString(),
            filename: filename,
            message: `Reminder: Review "${filename}" — set via Legal Document Demystifier`
        });
        localStorage.setItem('legalReminders', JSON.stringify(reminders));

        // Schedule in-tab notification if tab stays open
        setTimeout(() => {
            new Notification('Legal Document Reminder', {
                body: `Time to review: ${filename}`,
                icon: '/static/favicon.ico'
            });
        }, delay);
    }

    // Check pending reminders on page load (in case tab was reopened)
    checkPendingReminders();

    function checkPendingReminders() {
        if (!('Notification' in window)) return;
        if (Notification.permission !== 'granted') return;

        const reminders = JSON.parse(localStorage.getItem('legalReminders') || '[]');
        const now = new Date();
        const remaining = [];

        reminders.forEach(r => {
            const t = new Date(r.time);
            const delay = t - now;

            if (delay <= 0) {
                // Due already — fire immediately
                new Notification('Legal Document Reminder (overdue)', {
                    body: r.message
                });
            } else {
                // Schedule
                setTimeout(() => {
                    new Notification('Legal Document Reminder', {
                        body: r.message
                    });
                }, delay);
                remaining.push(r);
            }
        });

        localStorage.setItem('legalReminders', JSON.stringify(remaining));
    }

});

// =============================================
// CANVAS SIGNATURE — Draw Mode
// =============================================
let canvas, ctx;
let isDrawing = false;
let penColor = '#000000';
let penSize  = 2;
let drawHistory = []; // For undo

function initCanvas() {
    canvas = document.getElementById('signatureCanvas');
    if (!canvas || canvas._initialized) return;
    canvas._initialized = true;

    ctx = canvas.getContext('2d');
    ctx.strokeStyle = penColor;
    ctx.lineWidth   = penSize;
    ctx.lineCap     = 'round';
    ctx.lineJoin    = 'round';

    // Mouse events
    canvas.addEventListener('mousedown',  startDraw);
    canvas.addEventListener('mousemove',  draw);
    canvas.addEventListener('mouseup',    endDraw);
    canvas.addEventListener('mouseleave', endDraw);

    // Touch events (mobile)
    canvas.addEventListener('touchstart', e => { e.preventDefault(); startDraw(e.touches[0]); }, { passive: false });
    canvas.addEventListener('touchmove',  e => { e.preventDefault(); draw(e.touches[0]);      }, { passive: false });
    canvas.addEventListener('touchend',   endDraw);
}

function getPos(e) {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width  / rect.width;
    const scaleY = canvas.height / rect.height;
    return {
        x: (e.clientX - rect.left) * scaleX,
        y: (e.clientY - rect.top)  * scaleY
    };
}

function startDraw(e) {
    isDrawing = true;
    const pos = getPos(e);
    ctx.beginPath();
    ctx.moveTo(pos.x, pos.y);
    // Save state for undo
    drawHistory.push(ctx.getImageData(0, 0, canvas.width, canvas.height));
}

function draw(e) {
    if (!isDrawing) return;
    const pos = getPos(e);
    ctx.lineTo(pos.x, pos.y);
    ctx.stroke();
}

function endDraw() {
    isDrawing = false;
}

function clearCanvas() {
    if (!canvas) canvas = document.getElementById('signatureCanvas');
    if (!ctx) ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    drawHistory = [];
}

function undoCanvas() {
    if (!canvas) canvas = document.getElementById('signatureCanvas');
    if (!ctx) ctx = canvas.getContext('2d');
    if (drawHistory.length === 0) return;
    const last = drawHistory.pop();
    ctx.putImageData(last, 0, 0);
}

function updatePenColor(color) {
    penColor = color;
    if (ctx) ctx.strokeStyle = color;
}

function updatePenSize(size) {
    penSize = parseInt(size);
    if (ctx) ctx.lineWidth = penSize;
}

// =============================================
// TYPED SIGNATURE — Type Mode
// =============================================
function renderTypedSignature(text) {
    const canvas = document.getElementById('typedCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const font = document.getElementById('signatureFont')?.value || "'Dancing Script', cursive";

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    if (!text.trim()) return;

    ctx.font        = `48px ${font}`;
    ctx.fillStyle   = '#000000';
    ctx.textBaseline = 'middle';
    ctx.textAlign   = 'center';
    ctx.fillText(text, canvas.width / 2, canvas.height / 2);
}

// =============================================
// SWITCH SIGNATURE MODE
// =============================================
function switchSignatureMode(mode) {
    const drawMode = document.getElementById('drawMode');
    const typeMode = document.getElementById('typeMode');
    const tabDraw  = document.getElementById('tab-draw');
    const tabType  = document.getElementById('tab-type');

    if (mode === 'draw') {
        drawMode.style.display = 'block';
        typeMode.style.display = 'none';
        tabDraw.classList.add('active');
        tabType.classList.remove('active');
        initCanvas();
    } else {
        drawMode.style.display = 'none';
        typeMode.style.display = 'block';
        tabDraw.classList.remove('active');
        tabType.classList.add('active');
    }
}

// =============================================
// CAPTURE SIGNATURE AS BASE64 PNG
// =============================================
function captureSignatureData() {
    const drawMode = document.getElementById('drawMode');
    const isDrawMode = drawMode && drawMode.style.display !== 'none';

    if (isDrawMode) {
        const c = document.getElementById('signatureCanvas');
        if (!c) return null;
        // Check if canvas is blank
        const pixelData = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        const hasContent = Array.from(pixelData).some(v => v !== 0);
        if (!hasContent) return null;
        return c.toDataURL('image/png');
    } else {
        const c = document.getElementById('typedCanvas');
        if (!c) return null;
        const typedText = document.getElementById('typedSignatureText')?.value?.trim();
        if (!typedText) return null;
        return c.toDataURL('image/png');
    }
}
