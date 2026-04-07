const jdInput = document.getElementById('jdInput');
const saveJdBtn = document.getElementById('saveJdBtn');
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const uploadResumesBtn = document.getElementById('uploadResumesBtn');
const runBtn = document.getElementById('runBtn');
const loader = document.getElementById('loader');
const statusMsg = document.getElementById('statusMsg');
const resultsTable = document.getElementById('resultsTable');
const noResults = document.getElementById('noResults');
const clearHdfsBtn = document.getElementById('clearHdfsBtn');
const resumeCountEl = document.getElementById('resumeCount');

let selectedFiles = [];

// API Endpoints
const API_BASE = '/api';

// ---------- HDFS Status ----------
async function fetchHdfsStatus() {
    try {
        const response = await fetch(`${API_BASE}/hdfs-status`);
        const data = await response.json();
        resumeCountEl.textContent = data.resume_count;
    } catch {
        resumeCountEl.textContent = '?';
    }
}

// Load on startup
fetchHdfsStatus();

// ---------- Clear HDFS Data ----------
clearHdfsBtn.onclick = async () => {
    if (!confirm('⚠️ This will delete ALL resumes, job descriptions, and previous results from HDFS. Continue?')) return;

    clearHdfsBtn.disabled = true;
    clearHdfsBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Clearing...';

    try {
        const response = await fetch(`${API_BASE}/clear-hdfs`, { method: 'POST' });
        const data = await response.json();
        if (response.ok) {
            statusMsg.innerText = '✅ All HDFS data cleared. Upload fresh resumes to start a new screening.';
            resultsTable.innerHTML = '';
            noResults.style.display = 'block';
            fetchHdfsStatus();
        } else {
            alert('Failed to clear: ' + (data.error || 'Unknown error'));
        }
    } catch (err) {
        console.error(err);
        alert('Failed to clear HDFS data.');
    } finally {
        clearHdfsBtn.disabled = false;
        clearHdfsBtn.innerHTML = '<i class="fa-solid fa-trash-can"></i> Clear All HDFS Data';
    }
};

// JD Syncing
saveJdBtn.onclick = async () => {
    const jdText = jdInput.value.trim();
    if (!jdText) return alert('Please enter job description text.');

    saveJdBtn.disabled = true;
    saveJdBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Syncing...';

    const formData = new FormData();
    formData.append('jd_text', jdText);

    try {
        const response = await fetch(`${API_BASE}/upload-jd`, {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        alert('Job requirements synced successfully!');
    } catch (err) {
        console.error(err);
        alert('Failed to sync job description.');
    } finally {
        saveJdBtn.disabled = false;
        saveJdBtn.innerHTML = '<i class="fa-solid fa-cloud-arrow-up"></i> Sync Job Requirements';
    }
};

// File Upload Handling
dropZone.onclick = () => fileInput.click();

dropZone.ondragover = (e) => { e.preventDefault(); dropZone.classList.add('dragover'); };
dropZone.ondragleave = () => dropZone.classList.remove('dragover');
dropZone.ondrop = (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    addFiles(e.dataTransfer.files);
};

fileInput.onchange = () => addFiles(fileInput.files);

function addFiles(files) {
    for (let file of files) {
        selectedFiles.push(file);
        const div = document.createElement('div');
        div.className = 'file-item';
        div.innerHTML = `<span>${file.name}</span> <i class="fa-solid fa-check" style="color: var(--success)"></i>`;
        fileList.appendChild(div);
    }
    if (selectedFiles.length > 0) uploadResumesBtn.classList.remove('hide');
}

uploadResumesBtn.onclick = async () => {
    if (selectedFiles.length === 0) return;

    uploadResumesBtn.disabled = true;
    uploadResumesBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing...';

    const formData = new FormData();
    selectedFiles.forEach(file => formData.append('resumes', file));

    try {
        const response = await fetch(`${API_BASE}/upload-resume`, {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        statusMsg.innerText = `Uploaded ${selectedFiles.length} resumes to HDFS system.`;
        selectedFiles = [];
        fileList.innerHTML = '';
        uploadResumesBtn.classList.add('hide');
        fetchHdfsStatus();  // Refresh count
    } catch (err) {
        console.error(err);
        alert('Failed to upload resumes.');
    } finally {
        uploadResumesBtn.disabled = false;
        uploadResumesBtn.innerHTML = '<i class="fa-solid fa-upload"></i> Upload & Process for HDFS';
    }
};

// Run Hadoop Screening
runBtn.onclick = async () => {
    runBtn.classList.add('hide');
    loader.style.display = 'block';
    statusMsg.innerText = 'Triggering Hadoop Clusters... Distributed screening in progress.';
    resultsTable.innerHTML = '';
    noResults.style.display = 'block';

    try {
        const response = await fetch(`${API_BASE}/run-screening`, {
            method: 'POST'
        });
        const data = await response.json();
        
        if (data.status === 'Success') {
            statusMsg.innerText = 'Screening Complete! Fetching results from HDFS output nodes...';
            await fetchResults();
        } else {
            throw new Error(data.error || 'Job failed');
        }
    } catch (err) {
        console.error(err);
        statusMsg.innerText = 'Error: ' + err.message;
        runBtn.classList.remove('hide');
        loader.style.display = 'none';
    }
};

async function fetchResults() {
    try {
        const response = await fetch(`${API_BASE}/results`);
        const data = await response.json();
        
        if (data.results && data.results.length > 0) {
            renderResults(data.results);
            noResults.style.display = 'none';
        } else {
            statusMsg.innerText = 'No matching candidates found.';
        }
    } catch (err) {
        console.error(err);
        statusMsg.innerText = 'Failed to fetch results.';
    } finally {
        loader.style.display = 'none';
        runBtn.classList.remove('hide');
    }
}

function renderResults(results) {
    resultsTable.innerHTML = '';
    results.forEach((res, index) => {
        const score = res.score;
        let scoreClass = 'score-low';
        if (score > 70) scoreClass = 'score-high';
        else if (score > 40) scoreClass = 'score-mid';

        const skills = res.matching_skills.split(',');
        const skillsHtml = skills.map(s => `<span class="skill-tag">${s}</span>`).join('');

        const row = document.createElement('tr');
        row.innerHTML = `
            <td><span class="rank">#${index + 1}</span></td>
            <td><strong>${res.candidate.replace('.txt', '')}</strong></td>
            <td><span class="score-badge ${scoreClass}">${score}% Match</span></td>
            <td><div class="skills-tags">${skillsHtml}</div></td>
        `;
        resultsTable.appendChild(row);
    });
}

