// --------------------------------------------------
// StockPulse Frontend Logic Dashboard
// Handles CSV uploading, inline edits, and exports
// --------------------------------------------------

document.addEventListener('DOMContentLoaded', () => {
    // State management
    let currentItems = [];
    let currentWarnings = [];
    let activeFilter = 'all'; // 'all', 'restock', 'out'
    let searchQuery = '';

    // DOM Elements
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('fileInput');
    const uploadStatus = document.getElementById('uploadStatus');
    const progressBar = document.getElementById('progressBar');
    const statusMessage = document.getElementById('statusMessage');
    const btnTriggerUpload = document.getElementById('btnTriggerUpload');
    const btnDownloadSample = document.getElementById('btnDownloadSample');
    
    // Warnings DOM
    const warningsCard = document.getElementById('warningsCard');
    const warningsList = document.getElementById('warningsList');
    const warningBadge = document.getElementById('warningBadge');

    // Stats DOM
    const statTotalItems = document.getElementById('statTotalItems');
    const statHealthyItems = document.getElementById('statHealthyItems');
    const statLowStock = document.getElementById('statLowStock');
    const statOutOfStock = document.getElementById('statOutOfStock');
    const statHealthScore = document.getElementById('statHealthScore');
    const statCardLow = document.getElementById('statCardLow');
    const statCardOut = document.getElementById('statCardOut');

    // Table & Control DOM
    const tableFilters = document.getElementById('tableFilters');
    const searchInput = document.getElementById('searchInput');
    const tabBtns = document.querySelectorAll('.tab-btn');
    const emptyState = document.getElementById('emptyState');
    const stockTable = document.getElementById('stockTable');
    const stockTableBody = document.getElementById('stockTableBody');

    // Export DOM
    const exportCard = document.getElementById('exportCard');
    const btnExport = document.getElementById('btnExport');

    // --------------------------------------------------
    // Event Listeners: Drag & Drop Upload
    // --------------------------------------------------
    
    // Browse button triggers input click
    btnTriggerUpload.addEventListener('click', () => fileInput.click());
    dropzone.addEventListener('click', () => fileInput.click());

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    // Drag-over styling hooks
    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        }, false);
    });

    dropzone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    // --------------------------------------------------
    // File Upload Handler (AJAX)
    // --------------------------------------------------
    function handleFileUpload(file) {
        if (!file.name.endsWith('.csv')) {
            showToast("Error: Only CSV files are supported.", "danger");
            return;
        }

        // Show loading progress
        uploadStatus.classList.remove('hidden');
        progressBar.style.width = '0%';
        statusMessage.textContent = `Uploading ${file.name}...`;

        // Simulate a smooth progress flow for nice UI UX
        let progress = 0;
        const progressInterval = setInterval(() => {
            if (progress < 80) {
                progress += Math.floor(Math.random() * 15) + 5;
                progressBar.style.width = `${Math.min(progress, 85)}%`;
            }
        }, 100);

        const formData = new FormData();
        formData.append('file', file);

        fetch('/api/analyze', {
            method: 'POST',
            body: formData
        })
        .then(response => {
            clearInterval(progressInterval);
            if (!response.ok) {
                return response.json().then(err => { throw new Error(err.detail || "Upload failed") });
            }
            return response.json();
        })
        .then(data => {
            progressBar.style.width = '100%';
            statusMessage.textContent = 'Parsing complete!';
            
            setTimeout(() => {
                uploadStatus.classList.add('hidden');
                loadData(data);
                showToast("Inventory loaded and parsed successfully!", "success");
            }, 400);
        })
        .catch(err => {
            clearInterval(progressInterval);
            progressBar.style.width = '0%';
            uploadStatus.classList.add('hidden');
            showToast(err.message, "danger");
            console.error("Upload error:", err);
        });
    }

    // --------------------------------------------------
    // Load and Parse Response Data into UI
    // --------------------------------------------------
    function loadData(analysis) {
        currentItems = analysis.items;
        currentWarnings = analysis.warnings;

        // Render warnings
        if (currentWarnings && currentWarnings.length > 0) {
            warningsCard.classList.remove('hidden');
            warningBadge.textContent = currentWarnings.length;
            warningsList.innerHTML = '';
            currentWarnings.forEach(warn => {
                const item = document.createElement('div');
                item.className = 'warning-item';
                item.textContent = warn;
                warningsList.appendChild(item);
            });
        } else {
            warningsCard.classList.add('hidden');
        }

        // Render filters panel
        tableFilters.classList.remove('hidden');
        emptyState.classList.add('hidden');
        stockTable.classList.remove('hidden');
        
        // Enable export builder
        exportCard.classList.remove('disabled');
        btnExport.removeAttribute('disabled');

        // Initial render & metrics
        recalculateAndRender();
    }

    // --------------------------------------------------
    // Live Calculation & Data Render
    // --------------------------------------------------
    function recalculateAndRender() {
        // Calculate totals
        const total = currentItems.length;
        const outOfStock = currentItems.filter(i => i.quantity <= 0).length;
        const lowStock = currentItems.filter(i => i.needs_restock && i.quantity > 0).length;
        const healthy = total - (outOfStock + lowStock);
        const healthScore = total > 0 ? Math.round((healthy / total) * 100) : 100;

        // Map status on elements
        animateNumber(statTotalItems, total);
        animateNumber(statHealthyItems, healthy);
        animateNumber(statLowStock, lowStock);
        animateNumber(statOutOfStock, outOfStock);
        statHealthScore.textContent = `${healthScore}%`;

        // Highlight alert metrics
        if (lowStock > 0) {
            statCardLow.classList.add('pulse-warning');
        } else {
            statCardLow.classList.remove('pulse-warning');
        }

        if (outOfStock > 0) {
            statCardOut.classList.add('pulse-danger');
        } else {
            statCardOut.classList.remove('pulse-danger');
        }

        // Dynamically recalculate and render warnings panel
        const activeWarnings = [];
        currentItems.forEach(item => {
            if (item.warnings && item.warnings.length > 0) {
                item.warnings.forEach(w => {
                    activeWarnings.push(`Row ${item.row_number} (${item.name}): ${w}`);
                });
            }
        });

        // Add non-item warnings (e.g. file structures/column lengths)
        if (currentWarnings) {
            currentWarnings.forEach(w => {
                if (!w.includes("Row ") || w.includes("Missing columns") || w.includes("Extra columns")) {
                    if (!activeWarnings.includes(w)) {
                        activeWarnings.push(w);
                    }
                }
            });
        }

        if (activeWarnings.length > 0) {
            warningsCard.classList.remove('hidden');
            warningBadge.textContent = activeWarnings.length;
            warningsList.innerHTML = '';
            activeWarnings.forEach(warn => {
                const div = document.createElement('div');
                div.className = 'warning-item';
                div.textContent = warn;
                warningsList.appendChild(div);
            });
        } else {
            warningsCard.classList.add('hidden');
        }

        // Render Table Body
        renderTableRows();
    }

    function renderTableRows() {
        stockTableBody.innerHTML = '';
        
        // Filter rows based on search query and active tab
        const filtered = currentItems.filter(item => {
            // Search filter
            const matchesSearch = item.name.toLowerCase().includes(searchQuery.toLowerCase());
            
            // Tab filter
            if (activeFilter === 'restock') {
                return matchesSearch && item.needs_restock;
            } else if (activeFilter === 'out') {
                return matchesSearch && item.quantity <= 0;
            }
            return matchesSearch;
        });

        if (filtered.length === 0) {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td colspan="8" style="text-align: center; color: var(--text-muted); padding: 40px 0;">No matching records found.</td>`;
            stockTableBody.appendChild(tr);
            return;
        }

        filtered.forEach(item => {
            const tr = document.createElement('tr');
            
            // Map status badges
            let badgeClass = 'status-ok';
            if (item.status === 'Out of Stock') {
                badgeClass = 'status-out';
            } else if (item.status === 'Low Stock') {
                badgeClass = 'status-low';
            }

            // Warnings alert
            const hasWarning = item.warnings && item.warnings.length > 0;
            let warningMarkup = '';
            if (hasWarning) {
                const warningsListItems = item.warnings.map(w => `<li>${w}</li>`).join('');
                warningMarkup = `
                    <div class="warning-container">
                        <span class="warning-indicator">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                        </span>
                        <div class="tooltip-content">
                            <div class="tooltip-title">Anomalies Detected</div>
                            <ul class="tooltip-body">
                                ${warningsListItems}
                            </ul>
                        </div>
                    </div>
                `;
            } else {
                warningMarkup = `<span style="color: var(--text-muted)">-</span>`;
            }

            // Priority badge styling
            let priorityBadgeClass = 'priority-none';
            if (item.priority_level === 'Critical') {
                priorityBadgeClass = 'priority-critical';
            } else if (item.priority_level === 'Low') {
                priorityBadgeClass = 'priority-low-stock';
            }

            // Suggested Reorder markup
            const reorderMarkup = item.suggested_reorder > 0
                ? `<span class="reorder-suggested-highlight">${item.suggested_reorder}</span>`
                : `<span class="reorder-suggested-none">0</span>`;

            tr.innerHTML = `
                <td style="color: var(--text-muted); font-weight: 600;">#${item.row_number}</td>
                <td style="font-weight: 500;">${item.name}</td>
                <td>
                    <div class="qty-controls">
                        <button class="qty-btn dec-qty" data-row="${item.row_number}">-</button>
                        <input type="number" class="qty-input qty-val-field" data-row="${item.row_number}" value="${item.quantity}" step="any">
                        <button class="qty-btn inc-qty" data-row="${item.row_number}">+</button>
                    </div>
                </td>
                <td>
                    <div class="qty-controls">
                        <button class="qty-btn dec-thresh" data-row="${item.row_number}">-</button>
                        <input type="number" class="qty-input thresh-val-field" data-row="${item.row_number}" value="${item.threshold}" step="any">
                        <button class="qty-btn inc-thresh" data-row="${item.row_number}">+</button>
                    </div>
                </td>
                <td>
                    <span class="status-badge ${badgeClass}">${item.status}</span>
                </td>
                <td>
                    <span class="priority-badge ${priorityBadgeClass}">${item.priority_level}</span>
                </td>
                <td style="text-align: center;">
                    ${reorderMarkup}
                </td>
                <td style="text-align: center;">
                    ${warningMarkup}
                </td>
            `;

            // Bind live row change listeners
            const qtyField = tr.querySelector('.qty-val-field');
            const threshField = tr.querySelector('.thresh-val-field');

            qtyField.addEventListener('change', (e) => updateItemQuantity(item.row_number, parseFloat(e.target.value) || 0));
            threshField.addEventListener('change', (e) => updateItemThreshold(item.row_number, parseFloat(e.target.value) || 0));

            tr.querySelector('.dec-qty').addEventListener('click', () => adjustQty(item.row_number, -1));
            tr.querySelector('.inc-qty').addEventListener('click', () => adjustQty(item.row_number, 1));
            tr.querySelector('.dec-thresh').addEventListener('click', () => adjustThresh(item.row_number, -1));
            tr.querySelector('.inc-thresh').addEventListener('click', () => adjustThresh(item.row_number, 1));

            stockTableBody.appendChild(tr);
        });
    }

    // --------------------------------------------------
    // Live Value Modifiers
    // --------------------------------------------------
    function adjustQty(rowNum, amount) {
        const item = currentItems.find(i => i.row_number === rowNum);
        if (item) {
            updateItemQuantity(rowNum, Math.max(0, item.quantity + amount));
        }
    }

    function adjustThresh(rowNum, amount) {
        const item = currentItems.find(i => i.row_number === rowNum);
        if (item) {
            updateItemThreshold(rowNum, Math.max(0, item.threshold + amount));
        }
    }

    function updateItemQuantity(rowNum, value) {
        const item = currentItems.find(i => i.row_number === rowNum);
        if (item) {
            item.quantity = value;
            if (item.warnings) {
                item.warnings = item.warnings.filter(w => !w.toLowerCase().includes("qty") && !w.toLowerCase().includes("quantity"));
            }
            recalculateItemStatus(item);
            recalculateAndRender();
        }
    }

    function updateItemThreshold(rowNum, value) {
        const item = currentItems.find(i => i.row_number === rowNum);
        if (item) {
            item.threshold = value;
            if (item.warnings) {
                item.warnings = item.warnings.filter(w => !w.toLowerCase().includes("threshold"));
            }
            recalculateItemStatus(item);
            recalculateAndRender();
        }
    }

    function recalculateItemStatus(item) {
        item.needs_restock = item.quantity <= item.threshold;
        
        if (!item.needs_restock) {
            item.priority_level = 'None';
            item.status = 'Healthy';
            item.suggested_reorder = 0;
        } else {
            // Priority logic
            if (item.quantity <= 0) {
                item.priority_level = 'Critical';
                item.status = 'Out of Stock';
            } else if (item.threshold > 0 && (item.quantity / item.threshold) < 0.25) {
                item.priority_level = 'Critical';
                item.status = 'Low Stock';
            } else {
                item.priority_level = 'Low';
                item.status = 'Low Stock';
            }
            
            // Suggested reorder
            const rawSuggested = (item.threshold * 2) - item.quantity;
            const suggested = Math.max(1, rawSuggested);
            item.suggested_reorder = (suggested % 1 === 0) ? Math.round(suggested) : Math.round(suggested * 100) / 100;
        }
    }

    // --------------------------------------------------
    // Filter & Search Controls
    // --------------------------------------------------
    searchInput.addEventListener('input', (e) => {
        searchQuery = e.target.value;
        renderTableRows();
    });

    tabBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            tabBtns.forEach(b => b.classList.remove('active'));
            e.target.classList.add('active');
            activeFilter = e.target.getAttribute('data-filter');
            renderTableRows();
        });
    });

    // --------------------------------------------------
    // Report Exporter
    // --------------------------------------------------
    btnExport.addEventListener('click', () => {
        const format = document.querySelector('input[name="reportFormat"]:checked').value;
        
        btnExport.setAttribute('disabled', 'true');
        btnExport.innerHTML = `
            <svg class="spinner" width="20" height="20" viewBox="0 0 50 50" style="animation: rotate 1.5s infinite linear;">
                <circle cx="25" cy="25" r="20" fill="none" stroke="currentColor" stroke-width="5" stroke-dasharray="80 200" stroke-linecap="round"/>
            </svg>
            Generating Report...
        `;

        fetch('/api/export-report', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                items: currentItems,
                format: format
            })
        })
        .then(response => {
            if (!response.ok) throw new Error("Failed to export report");
            
            // Get content disposition header to extract filename
            const disposition = response.headers.get('Content-Disposition');
            let filename = `stockPulse_report.${format}`;
            if (disposition && disposition.indexOf('attachment') !== -1) {
                const filenameRegex = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/;
                const matches = filenameRegex.exec(disposition);
                if (matches != null && matches[1]) {
                    filename = matches[1].replace(/['"]/g, '');
                }
            }
            return response.blob().then(blob => ({ blob, filename }));
        })
        .then(({ blob, filename }) => {
            // Prompt download
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.style.display = 'none';
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            showToast("Report exported successfully!", "success");
        })
        .catch(err => {
            showToast(err.message, "danger");
            console.error(err);
        })
        .finally(() => {
            btnExport.removeAttribute('disabled');
            btnExport.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                Generate Restock Report
            `;
        });
    });

    // --------------------------------------------------
    // UI Helpers & Styling Micro-animations
    // --------------------------------------------------
    function animateNumber(element, target) {
        let current = parseInt(element.textContent) || 0;
        if (current === target) return;
        
        const duration = 400; // ms
        const steps = 20;
        const stepTime = duration / steps;
        const difference = target - current;
        let step = 0;

        const timer = setInterval(() => {
            step++;
            element.textContent = Math.round(current + (difference * (step / steps)));
            if (step >= steps) {
                clearInterval(timer);
                element.textContent = target;
            }
        }, stepTime);
    }

    function showToast(message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `
            <div class="toast-content">
                <span>${message}</span>
            </div>
        `;
        document.body.appendChild(toast);
        
        // CSS for dynamic toast
        toast.setAttribute('style', `
            position: fixed;
            bottom: 24px;
            right: 24px;
            background: ${type === 'success' ? 'var(--success-bg)' : 'var(--danger-bg)'};
            border: 1px solid ${type === 'success' ? 'var(--success)' : 'var(--danger)'};
            color: ${type === 'success' ? 'var(--success)' : 'var(--danger)'};
            padding: 12px 24px;
            border-radius: var(--radius-sm);
            box-shadow: var(--shadow-md);
            backdrop-filter: blur(10px);
            z-index: 9999;
            font-size: 13px;
            font-weight: 600;
            animation: toastSlideIn 0.3s cubic-bezier(0.4, 0, 0.2, 1) forwards;
        `);

        // Inject keyframes if not present
        if (!document.getElementById('toast-styles')) {
            const style = document.createElement('style');
            style.id = 'toast-styles';
            style.innerHTML = `
                @keyframes toastSlideIn {
                    from { opacity: 0; transform: translateY(100px) scale(0.9); }
                    to { opacity: 1; transform: translateY(0) scale(1); }
                }
                @keyframes toastSlideOut {
                    from { opacity: 1; transform: translateY(0) scale(1); }
                    to { opacity: 0; transform: translateY(40px) scale(0.9); }
                }
                @keyframes rotate {
                    100% { transform: rotate(360deg); }
                }
            `;
            document.head.appendChild(style);
        }

        setTimeout(() => {
            toast.style.animation = 'toastSlideOut 0.3s cubic-bezier(0.4, 0, 0.2, 1) forwards';
            setTimeout(() => toast.remove(), 300);
        }, 3500);
    }
});
