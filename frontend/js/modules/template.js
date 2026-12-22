// Template Rewrite Module - Document Generation Service

export default class TemplateModule {
    constructor(container) {
        this.container = container;
        this.apiBaseUrl = 'http://localhost:8007';
        
        this.render();
        this.attachEvents();
    }
    
    render() {
        this.container.innerHTML = `
            <div class="module-header">
                <h2 class="module-title">📄 Document Generator</h2>
                <p class="module-description">
                    Create official letters and justification documents as Word files.
                </p>
            </div>

            <div class="template-container">
                <!-- Document Type Selection -->
                <div class="template-type-section">
                    <div class="section-header">
                        <h3 class="section-title">📋 Document Type</h3>
                    </div>
                    
                    <div class="type-buttons">
                        <button class="type-btn active" data-type="official_letter" id="letterBtn">
                            <div class="type-icon">📨</div>
                            <div class="type-name">Official Letter</div>
                            <div class="type-desc">Letter to other offices</div>
                        </button>
                        <button class="type-btn" data-type="justification" id="justificationBtn">
                            <div class="type-icon">📝</div>
                            <div class="type-name">Justification</div>
                            <div class="type-desc">Signed justification document</div>
                        </button>
                    </div>
                </div>

                <!-- Form Section -->
                <div class="template-form-section">
                    <div class="section-header">
                        <h3 class="section-title">✍️ Document Details</h3>
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">
                            <span>📌 Subject</span>
                        </label>
                        <input 
                            type="text" 
                            id="subject"
                            class="form-input"
                            placeholder="E.g. Purchase of software licences"
                        >
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">
                            <span>📝 Brief</span>
                        </label>
                        <textarea 
                            id="brief"
                            class="form-textarea"
                            placeholder="Describe the content of the document in a few sentences...

Example: The office software licences need to be renewed. We plan to buy licences for 50 users for one year."
                            rows="6"
                        ></textarea>
                    </div>
                    
                    <!-- Signatories (only for justification documents) -->
                    <div class="form-group" id="signatorySection" style="display: none;">
                        <label class="form-label">
                            <span>✍️ Signatories</span>
                            <button class="btn btn-secondary btn-sm" id="addSignerBtn">
                                <span>➕</span>
                                <span>Add Signatory</span>
                            </button>
                        </label>
                        <div id="signersList">
                            <!-- Signers will be added here -->
                        </div>
                    </div>
                    
                    <div class="form-actions">
                        <button class="btn btn-primary btn-lg" id="generateDocBtn">
                            <span>📄</span>
                            <span>Create Document</span>
                        </button>
                        <button class="btn btn-secondary" id="clearFormBtn">
                            <span>🗑️</span>
                            <span>Clear</span>
                        </button>
                        <button class="btn btn-secondary" id="sampleBtn">
                            <span>📋</span>
                            <span>Load Sample</span>
                        </button>
                    </div>
                </div>

                <!-- Results Section -->
                <div class="template-results-section" id="resultsSection" style="display: none;">
                    <div class="section-header">
                        <h3 class="section-title">✅ Document</h3>
                        <button class="btn btn-secondary btn-sm" id="downloadDocBtn">
                            <span>💾</span>
                            <span>Download DOCX</span>
                        </button>
                    </div>
                    
                    <div class="doc-preview" id="docPreview">
                        <!-- Document preview will appear here -->
                    </div>
                </div>
            </div>
        `;
        
        this.addTemplateStyles();
    }
    
    addTemplateStyles() {
        if (document.getElementById('template-styles')) return;
        
        const style = document.createElement('style');
        style.id = 'template-styles';
        style.textContent = `
            .template-container {
                display: grid;
                grid-template-columns: 1fr 1fr;
                grid-template-rows: auto 1fr;
                gap: 2rem;
            }
            
            .template-type-section {
                grid-column: 1 / -1;
                background: var(--bg-secondary);
                padding: 1.5rem;
                border-radius: 12px;
            }
            
            .template-form-section,
            .template-results-section {
                background: var(--bg-secondary);
                padding: 1.5rem;
                border-radius: 12px;
                display: flex;
                flex-direction: column;
            }
            
            .type-buttons {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 1rem;
                margin-top: 1rem;
            }
            
            .type-btn {
                padding: 1.5rem;
                background: white;
                border: 2px solid var(--border-color);
                border-radius: 12px;
                cursor: pointer;
                transition: all 0.2s;
                text-align: center;
            }
            
            .type-btn:hover {
                border-color: var(--primary-color);
                transform: translateY(-2px);
                box-shadow: var(--shadow-sm);
            }
            
            .type-btn.active {
                border-color: var(--primary-color);
                background: var(--primary-color);
                color: white;
            }
            
            .type-icon {
                font-size: 2rem;
                margin-bottom: 0.5rem;
            }
            
            .type-name {
                font-size: 1.125rem;
                font-weight: 700;
                margin-bottom: 0.25rem;
            }
            
            .type-desc {
                font-size: 0.875rem;
                opacity: 0.8;
            }
            
            .form-group {
                margin-bottom: 1.5rem;
            }
            
            .form-label {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 0.5rem;
                font-weight: 600;
                font-size: 0.875rem;
            }
            
            .form-input {
                width: 100%;
                padding: 0.75rem;
                border: 2px solid var(--border-color);
                border-radius: 8px;
                font-family: inherit;
                font-size: 0.875rem;
            }
            
            .form-input:focus {
                outline: none;
                border-color: var(--primary-color);
            }
            
            .form-textarea {
                width: 100%;
                padding: 0.75rem;
                border: 2px solid var(--border-color);
                border-radius: 8px;
                font-family: inherit;
                font-size: 0.875rem;
                resize: vertical;
                line-height: 1.6;
            }
            
            .form-textarea:focus {
                outline: none;
                border-color: var(--primary-color);
            }
            
            .signer-item {
                display: grid;
                grid-template-columns: 1fr 1fr auto;
                gap: 0.75rem;
                margin-bottom: 0.75rem;
                padding: 1rem;
                background: white;
                border-radius: 8px;
            }
            
            .signer-input {
                padding: 0.5rem;
                border: 1px solid var(--border-color);
                border-radius: 6px;
                font-size: 0.875rem;
            }
            
            .remove-signer-btn {
                padding: 0.5rem 1rem;
                background: #dc3545;
                color: white;
                border: none;
                border-radius: 6px;
                cursor: pointer;
                transition: all 0.2s;
            }
            
            .remove-signer-btn:hover {
                background: #c82333;
            }
            
            .form-actions {
                display: flex;
                gap: 0.75rem;
                flex-wrap: wrap;
                margin-top: auto;
                padding-top: 1rem;
            }
            
            .doc-preview {
                flex: 1;
                padding: 2rem;
                background: white;
                border: 2px solid var(--border-color);
                border-radius: 8px;
                overflow-y: auto;
                white-space: pre-wrap;
                line-height: 1.8;
                font-family: 'Times New Roman', serif;
            }
            
            @media (max-width: 1024px) {
                .template-container {
                    grid-template-columns: 1fr;
                }
                
                .type-buttons {
                    grid-template-columns: 1fr;
                }
            }
        `;
        document.head.appendChild(style);
    }
    
    attachEvents() {
        const letterBtn = document.getElementById('letterBtn');
        const justificationBtn = document.getElementById('justificationBtn');
        const addSignerBtn = document.getElementById('addSignerBtn');
        const generateDocBtn = document.getElementById('generateDocBtn');
        const clearFormBtn = document.getElementById('clearFormBtn');
        const sampleBtn = document.getElementById('sampleBtn');
        
        letterBtn.addEventListener('click', () => this.selectType('official_letter'));
        justificationBtn.addEventListener('click', () => this.selectType('justification'));
        addSignerBtn.addEventListener('click', () => this.addSigner());
        generateDocBtn.addEventListener('click', () => this.generateDocument());
        clearFormBtn.addEventListener('click', () => this.clearForm());
        sampleBtn.addEventListener('click', () => this.loadSample());
        
        this.selectedType = 'official_letter';
    }
    
    selectType(type) {
        this.selectedType = type;
        
        const letterBtn = document.getElementById('letterBtn');
        const justificationBtn = document.getElementById('justificationBtn');
        const signatorySection = document.getElementById('signatorySection');
        
        letterBtn.classList.toggle('active', type === 'official_letter');
        justificationBtn.classList.toggle('active', type === 'justification');
        signatorySection.style.display = type === 'justification' ? 'block' : 'none';
    }
    
    addSigner() {
        const signersList = document.getElementById('signersList');
        const signerId = Date.now();
        
        const signerDiv = document.createElement('div');
        signerDiv.className = 'signer-item';
        signerDiv.dataset.signerId = signerId;
        signerDiv.innerHTML = `
            <input type="text" class="signer-input signer-name" placeholder="Full name">
            <input type="text" class="signer-input signer-title" placeholder="Job title">
            <button class="remove-signer-btn" onclick="this.closest('.signer-item').remove()">
                🗑️
            </button>
        `;
        
        signersList.appendChild(signerDiv);
    }
    
    async generateDocument() {
        const subject = document.getElementById('subject').value.trim();
        const brief = document.getElementById('brief').value.trim();
        const generateDocBtn = document.getElementById('generateDocBtn');
        
        if (!subject || !brief) {
            alert('Please fill in the subject and the brief');
            return;
        }
        
        const requestData = {
            subject: subject,
            brief: brief,
            format_type: this.selectedType,
            signatories: []
            };
        
        if (this.selectedType === 'justification') {
            const signerItems = document.querySelectorAll('.signer-item');
            requestData.signatories = Array.from(signerItems).map(item => ({
                name: item.querySelector('.signer-name').value.trim(),
                title: item.querySelector('.signer-title').value.trim()
            })).filter(s => s.name && s.title);
        }
        
        try {
            generateDocBtn.disabled = true;
            generateDocBtn.innerHTML = `
                <div class="spinner" style="width: 20px; height: 20px; border-width: 2px; margin: 0;"></div>
                <span>Creating the document...</span>
            `;
            
            const endpoint = `${this.apiBaseUrl}/generate-document`;
            
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });
            
            if (!response.ok) {
                throw new Error(`API error: ${response.status}`);
            }
            
            const data = await response.json();
            this.displayDocument(data);
            
        } catch (error) {
            console.error('Document generation error:', error);
            alert('The document could not be created: ' + error.message);
        } finally {
            generateDocBtn.disabled = false;
            generateDocBtn.innerHTML = `
                <span>📄</span>
                <span>Create Document</span>
            `;
        }
    }
    
    displayDocument(data) {
        const resultsSection = document.getElementById('resultsSection');
        const docPreview = document.getElementById('docPreview');
        
        resultsSection.style.display = 'flex';
        docPreview.textContent = data.content;
        
        // Store data for download
        this.currentDocData = data;
        
        // Attach download button event
        const downloadDocBtn = document.getElementById('downloadDocBtn');
        downloadDocBtn.onclick = () => this.downloadDocument();
    }
    
    downloadDocument() {
        if (!this.currentDocData || !this.currentDocData.file_path) {
            alert('There is no document to download');
            return;
        }
        
        // The path looks like /app/outputs/name_1a2b3c4d.docx
        const fileName = this.currentDocData.file_path.split('/').pop();
        const downloadUrl = `${this.apiBaseUrl}/outputs/${fileName}`;
        
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = fileName;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }
    
    clearForm() {
        document.getElementById('subject').value = '';
        document.getElementById('brief').value = '';
        document.getElementById('signersList').innerHTML = '';
        document.getElementById('resultsSection').style.display = 'none';
    }
    
    loadSample() {
        if (this.selectedType === 'official_letter') {
            document.getElementById('subject').value = 'Purchase of software licences';
            document.getElementById('brief').value = 'The office software licences need to be renewed. We plan to buy licences for 50 users for one year. The purchase should be completed by the end of October.';
        } else {
            document.getElementById('subject').value = 'Purchase of an AI server';
            document.getElementById('brief').value = 'We need a server with a data centre GPU to run language models inside our own network.';
            
            // Add sample signer
            const signersList = document.getElementById('signersList');
            signersList.innerHTML = '';
            this.addSigner();
            setTimeout(() => {
                document.querySelector('.signer-name').value = 'Jane Smith';
                document.querySelector('.signer-title').value = 'IT Manager';
            }, 100);
        }
    }
}




