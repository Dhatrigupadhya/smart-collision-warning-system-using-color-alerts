let currentLevel = "GREEN";
let yellowWarningCount = 0;
let isRedAlertActive = false;

// Audio variables
let audioCtx = null;
let buzzerInterval = null;
let yellowTimeout = null;
let redTimeout = null;

/**
 * Initializes the Web Audio API Context.
 * Required to be called from a user interaction (button click).
 */
function initAudio() {
    if (!audioCtx) {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        audioCtx = new AudioContext();
    }
    if (audioCtx.state === 'suspended') {
        audioCtx.resume();
    }
}

/**
 * Generates a sharp buzzer beep using an oscillator.
 */
function playBuzzer() {
    if (!audioCtx) return;
    const oscillator = audioCtx.createOscillator();
    const gainNode = audioCtx.createGain();
    
    oscillator.connect(gainNode);
    gainNode.connect(audioCtx.destination);
    
    oscillator.type = 'square';
    oscillator.frequency.value = 850; // Sharp beep frequency
    
    // Envelope for crisp sound
    gainNode.gain.setValueAtTime(1, audioCtx.currentTime);
    gainNode.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.15);
    
    oscillator.start(audioCtx.currentTime);
    oscillator.stop(audioCtx.currentTime + 0.15);
}

/**
 * Uses the Web Speech API to syntheize a voice warning.
 */
function speakWarning(text) {
    if ('speechSynthesis' in window) {
        // Cancel any pending speech so it doesn't backlog
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.rate = 1.1; // Slightly faster for urgency
        utterance.pitch = 1.0;
        window.speechSynthesis.speak(utterance);
    }
}

/**
 * Handles the logic for YELLOW state (Warning 3 times).
 */
function triggerYellowWarning() {
    if (currentLevel === 'YELLOW' && yellowWarningCount < 3) {
        speakWarning("Warning! Object nearby");
        yellowWarningCount++;
        // Schedule next warning if we stay in yellow
        yellowTimeout = setTimeout(triggerYellowWarning, 3000); 
    }
}

/**
 * Handles the logic for RED state (Continuous Voice).
 */
function triggerRedWarning() {
    if (currentLevel === 'RED') {
        speakWarning("Danger! Collision Risk");
        // Repeat voice warning every 3 seconds while in danger
        redTimeout = setTimeout(triggerRedWarning, 3000);
    }
}

/**
 * Updates the UI and triggers appropriate alerts based on backend status.
 */
function updateUI(data) {
    const body = document.body;
    const levelBox = document.getElementById('level-box');
    const objectBox = document.getElementById('object-box');
    const distanceBox = document.getElementById('distance-box');
    
    // Update textual information
    document.getElementById('level-value').innerText = data.level;
    document.getElementById('object-value').innerText = data.object;
    document.getElementById('distance-value').innerText = data.distance_label;
    
    // Update body class for background transitions
    body.className = '';
    body.classList.add('state-' + data.level.toLowerCase());
    
    // Update status boxes colors
    [levelBox, objectBox, distanceBox].forEach(box => {
        box.className = 'status-box ' + data.level.toLowerCase();
    });
    
    // State machine logic for alerts
    if (data.level !== currentLevel) {
        currentLevel = data.level;
        
        // --- Cleanup Previous State ---
        clearTimeout(yellowTimeout);
        clearTimeout(redTimeout);
        
        if (currentLevel !== 'YELLOW') {
            yellowWarningCount = 0; // Reset counter when leaving yellow
        }
        
        if (currentLevel !== 'RED') {
            isRedAlertActive = false;
            if (buzzerInterval) {
                clearInterval(buzzerInterval);
                buzzerInterval = null;
            }
        }
        
        // --- Trigger New State Actions ---
        if (currentLevel === 'YELLOW') {
            triggerYellowWarning();
        } 
        else if (currentLevel === 'RED') {
            isRedAlertActive = true;
            if (!buzzerInterval) {
                // Continuous buzzer every 300ms
                buzzerInterval = setInterval(playBuzzer, 300);
            }
            triggerRedWarning();
        }
    }
}

/**
 * Polls the backend server for the current detection status.
 */
function fetchStatus() {
    fetch('/status')
        .then(response => response.json())
        .then(data => updateUI(data))
        .catch(err => console.error("Error fetching collision status:", err));
}

// Only start polling if we are on the dashboard (level-box exists)
if (document.getElementById('level-box')) {
    setInterval(fetchStatus, 500); // Poll every 500ms
}
