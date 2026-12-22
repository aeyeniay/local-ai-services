// PII Masking Module - Personal Data Masking Service

export default class PIIMaskingModule {
    constructor(container) {
        this.container = container;
        this.apiUrl = 'http://localhost:8000/mask';
        
        this.render();
        this.attachEvents();
    }
    
    render() {
        this.container.innerHTML = `
            <div class="module-header">
                <h2 class="module-title">🔒 Personal Data Masking</h2>
                <p class="module-description">
                    Find and mask personal data in a text (names, phone numbers, e-mail addresses, ID numbers and more).
                </p>
            </div>

            <div class="pii-container">
                <!-- Input Section -->
                <div class="pii-input-section">
                    <div class="section-header">
                        <h3 class="section-title">📝 Text</h3>
                    </div>
                    
                    <textarea 
                        id="inputText" 
                        class="pii-textarea"
                        placeholder="Paste a text that contains personal data...

Example:
Dear Jane Smith,
National ID: 12345678901
Phone: +44 20 7946 0000
E-mail: jane.smith@example.com
Address: 12 Example Street, London"
                        rows="12"
                    ></textarea>
                    
                    <div class="pii-actions">
                        <button class="btn btn-primary btn-lg" id="maskBtn">
                            <span>🔒</span>
                            <span>Mask</span>
                        </button>
                        <button class="btn btn-secondary" id="clearBtn">
                            <span>🗑️</span>
                            <span>Clear</span>
                        </button>
                        <button class="btn btn-secondary" id="sampleBtn">
                            <span>📋</span>
                            <span>Load Sample Text</span>
                        </button>
                    </div>
                </div>

                <!-- Results Section -->
                <div class="pii-results-section" id="resultsSection" style="display: none;">
                    <div class="section-header">
                        <h3 class="section-title">✅ Masked Text</h3>
                        <span class="results-badge" id="maskedCount">0 items masked</span>
                    </div>
                    
                    <div class="pii-output" id="outputText">
                        <!-- Masked text will appear here -->
                    </div>
                    
                    <div class="pii-stats" id="statsSection">
                        <!-- Statistics will appear here -->
                    </div>
                    
                    <div class="pii-actions">
                        <button class="btn btn-secondary" id="copyBtn">
                            <span>📋</span>
                            <span>Copy</span>
                        </button>
                        <button class="btn btn-secondary" id="downloadBtn">
                            <span>💾</span>
                            <span>Download (.txt)</span>
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        this.addPIIStyles();
    }
    
    addPIIStyles() {
        if (document.getElementById('pii-styles')) return;
        
        const style = document.createElement('style');
        style.id = 'pii-styles';
        style.textContent = `
            .pii-container {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 2rem;
                height: 100%;
            }
            
            .pii-input-section,
            .pii-results-section {
                display: flex;
                flex-direction: column;
                background: var(--bg-secondary);
                padding: 1.5rem;
                border-radius: 12px;
                min-height: 500px;
            }
            
            .section-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 1rem;
            }
            
            .content .section-title {
                font-size: 1.125rem;
                font-weight: 600;
                color: var(--text-primary);
                margin: 0;
            }
            
            .results-badge {
                background: var(--primary-color);
                color: white;
                padding: 0.375rem 0.75rem;
                border-radius: 20px;
                font-size: 0.875rem;
                font-weight: 500;
            }
            
            .pii-textarea {
                flex: 1;
                width: 100%;
                padding: 1rem;
                border: 2px solid var(--border-color);
                border-radius: 8px;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 0.875rem;
                resize: none;
                line-height: 1.6;
            }
            
            .pii-textarea:focus {
                outline: none;
                border-color: var(--primary-color);
            }
            
            .pii-output {
                flex: 1;
                padding: 1rem;
                background: white;
                border: 2px solid var(--border-color);
                border-radius: 8px;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 0.875rem;
                line-height: 1.6;
                overflow-y: auto;
                white-space: pre-wrap;
                word-wrap: break-word;
            }
            
            .pii-stats {
                margin-top: 1rem;
                padding: 1rem;
                background: #f8f9fa;
                border-radius: 8px;
            }
            
            .stats-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 1rem;
            }
            
            .stat-item {
                text-align: center;
            }
            
            .stat-value {
                font-size: 1.5rem;
                font-weight: 700;
                color: var(--primary-color);
                display: block;
            }
            
            .stat-label {
                font-size: 0.75rem;
                color: var(--text-secondary);
                margin-top: 0.25rem;
                display: block;
            }
            
            .pii-actions {
                display: flex;
                gap: 0.75rem;
                margin-top: 1rem;
                flex-wrap: wrap;
            }
            
            .masked-text {
                background: #fff3cd;
                padding: 0.125rem 0.25rem;
                border-radius: 3px;
                font-weight: 600;
                color: #856404;
            }
            
            @media (max-width: 1024px) {
                .pii-container {
                    grid-template-columns: 1fr;
                }
            }
        `;
        document.head.appendChild(style);
    }
    
    attachEvents() {
        const maskBtn = document.getElementById('maskBtn');
        const clearBtn = document.getElementById('clearBtn');
        const sampleBtn = document.getElementById('sampleBtn');
        const inputText = document.getElementById('inputText');
        
        maskBtn.addEventListener('click', () => this.maskText());
        clearBtn.addEventListener('click', () => this.clearAll());
        sampleBtn.addEventListener('click', () => this.loadSample());
    }
    
    async maskText() {
        const inputText = document.getElementById('inputText');
        const maskBtn = document.getElementById('maskBtn');
        const text = inputText.value.trim();
        
        if (!text) {
            alert('Please enter a text');
            return;
        }
        
        try {
            maskBtn.disabled = true;
            maskBtn.innerHTML = `
                <div class="spinner" style="width: 20px; height: 20px; border-width: 2px; margin: 0;"></div>
                <span>Masking...</span>
            `;
            
            const response = await fetch(this.apiUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ text: text })
            });
            
            if (!response.ok) {
                throw new Error(`API error: ${response.status}`);
            }
            
            const data = await response.json();
            this.displayResults(data);
            
        } catch (error) {
            console.error('Masking error:', error);
            alert('The text could not be masked: ' + error.message);
        } finally {
            maskBtn.disabled = false;
            maskBtn.innerHTML = `
                <span>🔒</span>
                <span>Mask</span>
            `;
        }
    }
    
    displayResults(data) {
        const resultsSection = document.getElementById('resultsSection');
        const outputText = document.getElementById('outputText');
        const maskedCount = document.getElementById('maskedCount');
        const statsSection = document.getElementById('statsSection');
        
        resultsSection.style.display = 'flex';
        
        // Display masked text
        outputText.textContent = data.masked_text;
        
        // Count what was really masked
        const entities = data.masked_entities || [];
        const totalMasked = entities.length;
        maskedCount.textContent = `${totalMasked} items masked`;
        
        // Display statistics
        if (entities.length > 0) {
            const entityTypes = {};
            entities.forEach(entity => {
                entityTypes[entity.type] = (entityTypes[entity.type] || 0) + 1;
            });
            
            const typeLabels = {
                'PERSON': '👤 Name',
                'PHONE': '📞 Phone',
                'EMAIL': '📧 E-mail',
                'ID_NUMBER': '🆔 National ID',
                'IBAN': '🏦 IBAN',
                'ADDRESS': '📍 Address',
                'BIRTH_DATE': '📅 Date of Birth',
                'BIRTH_PLACE': '🏠 Place of Birth',
                'CREDIT_CARD': '💳 Credit Card',
                'PASSPORT': '🛂 Passport',
                'IP_ADDRESS': '🌐 IP Address',
                'GENDER': '⚧ Gender',
                'HEALTH': '🏥 Health',
                'BIOMETRIC': '👆 Biometric'
            };
            
            statsSection.innerHTML = `
                <div class="stats-grid">
                    ${Object.entries(entityTypes).map(([type, count]) => `
                        <div class="stat-item">
                            <span class="stat-value">${count}</span>
                            <span class="stat-label">${typeLabels[type] || type}</span>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        // Attach copy and download button events
        const copyBtn = document.getElementById('copyBtn');
        const downloadBtn = document.getElementById('downloadBtn');
        
        copyBtn.onclick = () => this.copyToClipboard(data.masked_text);
        downloadBtn.onclick = () => this.downloadText(data.masked_text);
    }
    
    copyToClipboard(text) {
        navigator.clipboard.writeText(text).then(() => {
            const copyBtn = document.getElementById('copyBtn');
            const originalHTML = copyBtn.innerHTML;
            copyBtn.innerHTML = '<span>✅</span><span>Copied!</span>';
            setTimeout(() => {
                copyBtn.innerHTML = originalHTML;
            }, 2000);
        });
    }
    
    downloadText(text) {
        const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `masked_text_${Date.now()}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
    
    clearAll() {
        document.getElementById('inputText').value = '';
        document.getElementById('resultsSection').style.display = 'none';
    }
    
    loadSample() {
        const sample = `Dear Jane Smith,

National ID: 12345678901
Phone: +44 20 7946 0000
E-mail: jane.smith@example.com
IBAN: GB82 WEST 1234 5698 7654 32
Address: 12 Example Street, London

We received your application on 15 October 2025.

Kind regards,
Human Resources, Example Ltd`;
        
        document.getElementById('inputText').value = sample;
    }
}

