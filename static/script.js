// ============= GLOBAL STATE =============
let currentCandidateId = null;
let allCandidates = {};
let pollingIntervals = {};

const API_BASE = 'http://localhost:5000/api';

// ============= INITIALIZATION =============
document.addEventListener('DOMContentLoaded', function() {
    loadRoles();
    setupEventListeners();
    startAutoRefresh();
});

function setupEventListeners() {
    // Tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            switchTab(this.dataset.tab);
        });
    });

    // Form submission
    document.getElementById('candidateForm').addEventListener('submit', handleFormSubmit);
}

// ============= TAB SWITCHING =============
function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    // Remove active class from all buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    // Show selected tab
    document.getElementById(tabName).classList.add('active');

    // Mark button as active
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

    // Load data for tab
    if (tabName === 'pipeline') {
        loadPipelineView();
    } else if (tabName === 'shortlist') {
        loadCandidatesByStatus('shortlist');
    } else if (tabName === 'rejected') {
        loadCandidatesByStatus('reject');
    } else if (tabName === 'pending-hitl') {
        loadCandidatesByStatus('maybe');
    }
}

// ============= FORM HANDLING =============
async function loadRoles() {
    try {
        const response = await fetch(`${API_BASE}/roles`);
        const data = await response.json();
        
        const select = document.getElementById('candidateRole');
        data.roles.forEach(role => {
            const option = document.createElement('option');
            option.value = role;
            option.textContent = role;
            select.appendChild(option);
        });
    } catch (error) {
        console.error('Error loading roles:', error);
    }
}

async function handleFormSubmit(e) {
    e.preventDefault();

    const name = document.getElementById('candidateName').value.trim();
    const email = document.getElementById('candidateEmail').value.trim();
    const role = document.getElementById('candidateRole').value.trim();
    const resume_text = document.getElementById('resumeText').value.trim();

    if (!name || !email || !role || !resume_text) {
        alert('Please fill all fields');
        return;
    }

    // Show processing modal
    showProcessingModal();
    updateProcessingStep('Initializing...');

    try {
        const response = await fetch(`${API_BASE}/candidate/create`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, role, resume_text })
        });

        const data = await response.json();

        if (response.ok) {
            currentCandidateId = data.candidate_id;
            
            // Clear form
            document.getElementById('candidateForm').reset();

            // Start polling for updates
            startPolling(data.candidate_id);

        } else {
            alert('Error: ' + data.error);
            closeProcessingModal();
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Error submitting form');
        closeProcessingModal();
    }
}

// ============= POLLING & UPDATES =============
function startPolling(candidateId) {
    // Poll every 2 seconds
    const interval = setInterval(async () => {
        try {
            const response = await fetch(`${API_BASE}/candidate/${candidateId}/status`);
            const state = await response.json();

            allCandidates[candidateId] = state;

            // Update progress
            updateProcessingStep(state.current_step);
            updateProgressBar(state.current_step);

            // If complete, stop polling
            if (state.current_step === 'complete') {
                clearInterval(interval);
                delete pollingIntervals[candidateId];

                setTimeout(() => {
                    closeProcessingModal();
                    
                    // Show HITL if needed
                    if (state.hitl_required && state.hitl_status === '') {
                        showHITLModal(candidateId, state);
                    } else {
                        alert(`Processing complete! Decision: ${state.decision}`);
                        loadPipelineView();
                    }
                }, 1000);
            }
        } catch (error) {
            console.error('Polling error:', error);
        }
    }, 2000);

    pollingIntervals[candidateId] = interval;
}

function startAutoRefresh() {
    // Refresh pipeline every 5 seconds
    setInterval(() => {
        const activeTab = document.querySelector('.tab-content.active').id;
        if (activeTab === 'pipeline') {
            loadPipelineView();
        }
    }, 5000);
}

// ============= PROCESSING MODAL =============
function showProcessingModal() {
    document.getElementById('processingModal').classList.add('show');
}

function closeProcessingModal() {
    document.getElementById('processingModal').classList.remove('show');
}

function updateProcessingStep(step) {
    const stepNames = {
        'input': '📝 Input',
        'parsing': '📄 Parsing Resume',
        'jd_fetch': '📋 Fetching Job Description',
        'matching': '🔗 Matching Skills',
        'scoring': '⭐ Scoring Candidate',
        'bias_check': '✅ Bias Check',
        'decision': '🎯 Making Decision',
        'hitl': '🔄 Awaiting Review',
        'email': '📧 Sending Email',
        'complete': '✨ Complete'
    };

    document.getElementById('processingStep').textContent = stepNames[step] || step;
}

function updateProgressBar(step) {
    const steps = ['input', 'parsing', 'jd_fetch', 'matching', 'scoring', 'bias_check', 'decision', 'email', 'complete'];
    const progress = ((steps.indexOf(step) + 1) / steps.length) * 100;
    document.getElementById('progressFill').style.width = progress + '%';
}

// ============= PIPELINE VIEW =============
async function loadPipelineView() {
    try {
        const response = await fetch(`${API_BASE}/candidates`);
        const data = await response.json();

        const container = document.getElementById('pipelineList');

        if (data.candidates.length === 0) {
            container.innerHTML = '<p class="loading">No candidates in pipeline yet...</p>';
            return;
        }

        container.innerHTML = data.candidates.map(candidate => `
            <div class="candidate-card ${candidate.decision}">
                <div class="candidate-header">
                    <div>
                        <div class="candidate-name">${candidate.name}</div>
                        <div class="candidate-role">${candidate.role}</div>
                    </div>
                    <div class="candidate-score">
                        <span class="score-value">${candidate.score.toFixed(0)}</span>
                    </div>
                </div>

                <div class="candidate-meta">
                    <div class="meta-item">📧 ${candidate.email}</div>
                    <div class="meta-item">📊 ${getDecisionBadge(candidate.decision)}</div>
                    <div class="meta-item">⚙️ ${candidate.step}</div>
                </div>

                <div class="candidate-buttons">
                    <button class="btn btn-primary" onclick="viewCandidateDetails('${candidate.id}')">View Details</button>
                    ${candidate.hitl_required ? `<button class="btn btn-warning" onclick="openHITLReview('${candidate.id}')">Review</button>` : ''}
                </div>
            </div>
        `).join('');

    } catch (error) {
        console.error('Error loading pipeline:', error);
    }
}

async function loadCandidatesByStatus(status) {
    try {
        const response = await fetch(`${API_BASE}/candidates/filter?status=${status}`);
        const data = await response.json();

        let containerId;
        if (status === 'shortlist') containerId = 'shortlistList';
        else if (status === 'reject') containerId = 'rejectedList';
        else if (status === 'maybe') containerId = 'pendingList';

        const container = document.getElementById(containerId);

        if (data.candidates.length === 0) {
            container.innerHTML = `<p class="loading">No ${status} candidates yet...</p>`;
            return;
        }

        container.innerHTML = data.candidates.map(candidate => `
            <div class="candidate-card ${status}">
                <div class="candidate-header">
                    <div>
                        <div class="candidate-name">${candidate.name}</div>
                        <div class="candidate-role">${candidate.role}</div>
                    </div>
                    <div class="candidate-score">
                        <span class="score-value">${candidate.score.toFixed(0)}</span>
                    </div>
                </div>

                <div class="candidate-meta">
                    <div class="meta-item">📧 ${candidate.email}</div>
                </div>

                <div class="candidate-buttons">
                    <button class="btn btn-primary" onclick="viewCandidateDetails('${candidate.id}')">View Details</button>
                </div>
            </div>
        `).join('');

    } catch (error) {
        console.error('Error loading candidates:', error);
    }
}

function getDecisionBadge(decision) {
    const badges = {
        'shortlist': '✅ Shortlisted',
        'reject': '❌ Rejected',
        'maybe': '🔄 Pending Review'
    };
    return badges[decision] || '⏳ Processing';
}

// ============= CANDIDATE DETAILS =============
async function viewCandidateDetails(candidateId) {
    try {
        const response = await fetch(`${API_BASE}/candidate/${candidateId}/details`);
        const data = await response.json();

        document.getElementById('detailsTitle').textContent = `${data.basic_info.name} - ${data.basic_info.role}`;

        // Basic Info
        document.getElementById('basicInfo').innerHTML = `
            <div class="detail-item">
                <strong>Name:</strong> ${data.basic_info.name}
            </div>
            <div class="detail-item">
                <strong>Email:</strong> ${data.basic_info.email}
            </div>
            <div class="detail-item">
                <strong>Role:</strong> ${data.basic_info.role}
            </div>
            <div class="detail-item">
                <strong>Status:</strong> ${getDecisionBadge(data.decision)}
            </div>
            <div class="detail-item">
                <strong>Score:</strong> ${data.scoring.score.toFixed(0)}/100
            </div>
            <div class="detail-item">
                <strong>Email Status:</strong> ${data.email_sent ? '✅ Sent' : '❌ Not Sent'}
            </div>
        `;

        // Skills
        document.getElementById('skillsInfo').innerHTML = `
            <div class="detail-item">
                <strong>Extracted Skills (${data.extraction.skills.length}):</strong><br>
                ${data.extraction.skills.slice(0, 10).map(s => `<span style="display: inline-block; background: #e0e7ff; padding: 4px 8px; margin: 4px; border-radius: 4px;">${s}</span>`).join('')}
            </div>
            <div class="detail-item">
                <strong>Matched Skills (${data.matching.matched_skills.length}):</strong><br>
                ${data.matching.matched_skills.map(s => `<span style="display: inline-block; background: #d1fae5; padding: 4px 8px; margin: 4px; border-radius: 4px; color: #065f46;">✓ ${s}</span>`).join('')}
            </div>
            <div class="detail-item">
                <strong>Missing Skills (${data.matching.missing_skills.length}):</strong><br>
                ${data.matching.missing_skills.map(s => `<span style="display: inline-block; background: #fee2e2; padding: 4px 8px; margin: 4px; border-radius: 4px; color: #991b1b;">✗ ${s}</span>`).join('')}
            </div>
        `;

        // Decision
        document.getElementById('decisionInfo').innerHTML = `
            <div class="detail-item">
                <strong>Decision:</strong> ${getDecisionBadge(data.decision)}
            </div>
            <div class="detail-item">
                <strong>Reasoning:</strong><br>
                ${data.scoring.reasoning}
            </div>
            <div class="detail-item">
                <strong>Bias Cleared:</strong> ${data.bias_cleared ? '✅ Yes' : '❌ No'}
            </div>
            ${data.bias_indicators.length > 0 ? `
                <div class="detail-item">
                    <strong>Bias Indicators:</strong><br>
                    ${data.bias_indicators.join(', ')}
                </div>
            ` : ''}
        `;

        showDetailsModal();

    } catch (error) {
        console.error('Error loading details:', error);
        alert('Error loading candidate details');
    }
}

function showDetailsModal() {
    document.getElementById('detailsModal').classList.add('show');
}

function closeDetailsModal() {
    document.getElementById('detailsModal').classList.remove('show');
}

function switchDetailsTab(tabName) {
    document.querySelectorAll('.detail-tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    document.querySelectorAll('.detail-tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    document.getElementById(tabName + '-tab').classList.add('active');
    event.target.classList.add('active');
}

// ============= HITL HANDLING =============
async function openHITLReview(candidateId) {
    try {
        const response = await fetch(`${API_BASE}/candidate/${candidateId}/details`);
        const data = await response.json();

        document.getElementById('hitlContent').innerHTML = `
            <div class="detail-item">
                <strong>Candidate:</strong> ${data.basic_info.name}
            </div>
            <div class="detail-item">
                <strong>Role:</strong> ${data.basic_info.role}
            </div>
            <div class="detail-item">
                <strong>Score:</strong> ${data.scoring.score.toFixed(0)}/100
            </div>
            <div class="detail-item">
                <strong>Analysis:</strong><br>
                ${data.scoring.reasoning}
            </div>
            ${data.bias_indicators.length > 0 ? `
                <div class="detail-item" style="background: #fef3c7; border: 2px solid #fbbf24;">
                    <strong>⚠️ Bias Indicators Found:</strong><br>
                    ${data.bias_indicators.join(', ')}
                </div>
            ` : ''}
        `;

        currentCandidateId = candidateId;
        showHITLModal();

    } catch (error) {
        console.error('Error opening HITL review:', error);
    }
}

function showHITLModal(candidateId, state) {
    if (candidateId) {
        currentCandidateId = candidateId;
    }

    document.getElementById('hitlModal').classList.add('show');
}

function closeHITLModal() {
    document.getElementById('hitlModal').classList.remove('show');
}

async function submitHITLDecision(decision) {
    if (!currentCandidateId) {
        alert('No candidate selected');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/candidate/${currentCandidateId}/hitl`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ decision })
        });

        const data = await response.json();

        if (response.ok) {
            alert(`${decision === 'approved' ? 'Approved' : 'Rejected'}! Email sent to ${data.message.split('to ')[1]}`);
            closeHITLModal();
            loadPipelineView();
        } else {
            alert('Error: ' + data.error);
        }
    } catch (error) {
        console.error('Error submitting HITL decision:', error);
        alert('Error submitting decision');
    }
}

// ============= UTILITY FUNCTIONS =============
function formatDate(dateString) {
    return new Date(dateString).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}
