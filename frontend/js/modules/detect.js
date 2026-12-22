// Detect Module - Object Detection Service

export default class DetectModule {
    constructor(container) {
        this.container = container;
        this.apiUrl = 'http://localhost:8003/detect';
        this.selectedFile = null;
        this.confidence = 0.3;
        
        this.render();
        this.attachEvents();
    }
    
    render() {
        this.container.innerHTML = `
            <div class="module-header">
                <h2 class="module-title">🔍 Object Detection</h2>
                <p class="module-description">
                    Finds the objects in an image and describes them.
                    Uses the Gemma3:27b model.
                </p>
            </div>

            <!-- Upload Section -->
            <div class="upload-section" id="uploadSection">
                <div class="upload-icon">📤</div>
                <h3 class="upload-title">Upload an Image</h3>
                <p class="upload-subtitle">
                    Drag a file here or click to choose one
                    <br>
                    <small>Supported formats: JPG, PNG, WEBP</small>
                </p>
                <input type="file" id="fileInput" class="file-input" accept="image/*">
                <button class="btn btn-primary" id="selectFileBtn">
                    <span>📁</span>
                    <span>Choose File</span>
                </button>
            </div>

            <!-- Preview Section (hidden by default) -->
            <div class="preview-section" id="previewSection" style="display: none;">
                <div class="preview-container">
                    <img id="previewImage" class="preview-image" alt="Preview">
                </div>
                
                <!-- Controls -->
                <div class="controls">
                    <div class="control-group">
                <label class="control-label">
                    Confidence threshold
                    <span class="slider-value" id="confidenceValue">30%</span>
                </label>
                        <input 
                            type="range" 
                            class="slider" 
                            id="confidenceSlider" 
                            min="0.1" 
                            max="1.0" 
                            step="0.1" 
                            value="0.3"
                        >
                        <small style="color: var(--text-secondary); font-size: 0.75rem;">
                            A lower value shows more objects
                        </small>
                    </div>
                    <div style="display: flex; gap: 0.5rem;">
                        <button class="btn btn-primary" id="analyzeBtn">
                            <span>🔍</span>
                            <span>Analyse</span>
                        </button>
                        <button class="btn btn-secondary" id="clearBtn">
                            <span>🗑️</span>
                            <span>Clear</span>
                        </button>
                    </div>
                </div>
            </div>

            <!-- Results Section -->
            <div class="results-section" id="resultsSection" style="display: none;">
                <div class="results-header">
                    <h3 class="results-title">📊 Detected Objects</h3>
                    <span class="results-count" id="resultsCount">0 objects found</span>
                </div>
                <div class="results-grid" id="resultsGrid">
                    <!-- Results will be inserted here -->
                </div>
            </div>
        `;
    }
    
    attachEvents() {
        const uploadSection = document.getElementById('uploadSection');
        const fileInput = document.getElementById('fileInput');
        const selectFileBtn = document.getElementById('selectFileBtn');
        const previewSection = document.getElementById('previewSection');
        const previewImage = document.getElementById('previewImage');
        const confidenceSlider = document.getElementById('confidenceSlider');
        const confidenceValue = document.getElementById('confidenceValue');
        const analyzeBtn = document.getElementById('analyzeBtn');
        const clearBtn = document.getElementById('clearBtn');
        
        // File selection
        selectFileBtn.addEventListener('click', () => fileInput.click());
        
        fileInput.addEventListener('change', (e) => {
            const file = e.target.files[0];
            if (file) {
                this.handleFileSelect(file);
            }
        });
        
        // Drag and drop
        uploadSection.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadSection.classList.add('dragover');
        });
        
        uploadSection.addEventListener('dragleave', () => {
            uploadSection.classList.remove('dragover');
        });
        
        uploadSection.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadSection.classList.remove('dragover');
            
            const file = e.dataTransfer.files[0];
            if (file && file.type.startsWith('image/')) {
                this.handleFileSelect(file);
            }
        });
        
        // Confidence slider
        confidenceSlider.addEventListener('input', (e) => {
            this.confidence = parseFloat(e.target.value);
            confidenceValue.textContent = '%' + Math.round(this.confidence * 100);
        });
        
        // Analyze button
        analyzeBtn.addEventListener('click', () => this.analyzeImage());
        
        // Clear button
        clearBtn.addEventListener('click', () => this.clearAll());
    }
    
    handleFileSelect(file) {
        this.selectedFile = file;
        
        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            const previewImage = document.getElementById('previewImage');
            previewImage.src = e.target.result;
            
            document.getElementById('uploadSection').style.display = 'none';
            document.getElementById('previewSection').style.display = 'block';
        };
        reader.readAsDataURL(file);
    }
    
    async analyzeImage() {
        if (!this.selectedFile) {
            alert('Please choose an image first');
            return;
        }
        
        const analyzeBtn = document.getElementById('analyzeBtn');
        const resultsSection = document.getElementById('resultsSection');
        const resultsGrid = document.getElementById('resultsGrid');
        
        try {
            // Show loading
            analyzeBtn.disabled = true;
            analyzeBtn.innerHTML = `
                <div class="spinner" style="width: 16px; height: 16px; border-width: 2px; margin: 0;"></div>
                <span>Analysing...</span>
            `;
            
            // Prepare form data
            const formData = new FormData();
            formData.append('image', this.selectedFile);
            formData.append('confidence', this.confidence);
            
            // Make API request
            const response = await fetch(this.apiUrl, {
                method: 'POST',
                body: formData
            });
            
            if (!response.ok) {
                throw new Error(`API error: ${response.status}`);
            }
            
            const data = await response.json();
            
            // Display results
            this.displayResults(data);
            
        } catch (error) {
            console.error('Analysis error:', error);
            resultsSection.style.display = 'block';
            resultsGrid.innerHTML = `
                <div class="error-message" style="grid-column: 1 / -1;">
                    <strong>⚠️ Analysis Error</strong>
                    <p>${error.message}</p>
                    <p style="font-size: 0.875rem; margin-top: 0.5rem;">
                        Check that the service is running: <code>curl http://localhost:8003/health</code>
                    </p>
                </div>
            `;
        } finally {
            // Reset button
            analyzeBtn.disabled = false;
            analyzeBtn.innerHTML = `
                <span>🔍</span>
                <span>Analyse</span>
            `;
        }
    }
    
    displayResults(data) {
        const resultsSection = document.getElementById('resultsSection');
        const resultsGrid = document.getElementById('resultsGrid');
        const resultsCount = document.getElementById('resultsCount');
        
        resultsSection.style.display = 'block';
        
        if (!data.objects || data.objects.length === 0) {
            resultsCount.textContent = '0 objects found';
            resultsGrid.innerHTML = `
                <div style="grid-column: 1 / -1; text-align: center; padding: 2rem; color: var(--text-secondary);">
                    <p style="font-size: 1.125rem; margin-bottom: 0.5rem;">🔍 No objects found</p>
                    <p style="font-size: 0.875rem;">Try a lower confidence threshold</p>
                </div>
            `;
            return;
        }
        
        // Filter by confidence threshold (convert to percentage for comparison)
        const confidenceThreshold = this.confidence * 100;
        const filteredObjects = data.objects.filter(obj => obj.confidence >= confidenceThreshold);
        
        resultsCount.textContent = `${filteredObjects.length} objects found (${data.total_objects} in total)`;
        
        if (filteredObjects.length === 0) {
            resultsGrid.innerHTML = `
                <div style="grid-column: 1 / -1; text-align: center; padding: 2rem; color: var(--text-secondary);">
                    <p style="font-size: 1.125rem; margin-bottom: 0.5rem;">🔍 No objects at this confidence threshold</p>
                    <p style="font-size: 0.875rem;">Try a lower threshold (now: ${Math.round(confidenceThreshold)}%)</p>
                </div>
            `;
            return;
        }
        
        // Sort by confidence
        const sortedObjects = [...filteredObjects].sort((a, b) => b.confidence - a.confidence);
        
        // Create result cards
        resultsGrid.innerHTML = sortedObjects.map(obj => this.createResultCard(obj)).join('');
    }
    
    createResultCard(obj) {
        const confidenceClass = 
            obj.confidence >= 80 ? 'confidence-high' :
            obj.confidence >= 50 ? 'confidence-medium' :
            'confidence-low';
        
        return `
            <div class="result-card">
                <div class="result-header">
                    <div class="result-name">${this.escapeHtml(obj.name)}</div>
                    <div class="confidence-badge ${confidenceClass}">
                        ${Number(obj.confidence)}%
                    </div>
                </div>
                <div class="result-details">
                    ${this.escapeHtml(obj.description || 'No description')}
                </div>
                ${obj.location ? `
                    <div class="result-location">
                        📍 ${this.escapeHtml(obj.location)}
                    </div>
                ` : ''}
            </div>
        `;
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    clearAll() {
        this.selectedFile = null;
        this.confidence = 0.3;
        
        document.getElementById('previewSection').style.display = 'none';
        document.getElementById('resultsSection').style.display = 'none';
        document.getElementById('uploadSection').style.display = 'block';
        document.getElementById('fileInput').value = '';
        document.getElementById('confidenceSlider').value = 0.3;
        document.getElementById('confidenceValue').textContent = '30%';
    }
}

