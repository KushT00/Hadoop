# Hadoop-Based Resume Screening & Candidate Ranking System

> **Status**: Planning Complete — Ready to Build  
> **Last Updated**: 2026-04-07  
> **Environment**: Hadoop 3.x on WSL (Ubuntu), Windows host for development  
> **Workspace**: `c:\Users\Kush Tejani\Downloads\BDA`

---

## 1. Project Overview

A scalable resume screening system that uses **Hadoop MapReduce** to process large volumes of resumes against job descriptions. It ranks candidates by similarity score and presents results through a **web-based UI** (not just terminal).

### Key Features
- HR uploads a **Job Description** (JD) with required skills/keywords
- Candidates upload **resumes** (`.txt` or `.pdf` converted to `.txt`)
- Hadoop MapReduce processes resumes in parallel on HDFS
- System computes **TF-IDF** based similarity scores
- Ranked results displayed in a **beautiful web dashboard**
- Download shortlisted candidates as CSV

---

## 2. Architecture

```
+----------------------------------------------------------+
|                    WEB UI (Frontend)                      |
|         HTML + CSS + JavaScript (Port 5000)               |
|   - HR Dashboard: Upload JD, View Rankings                |
|   - Candidate Portal: Upload Resume                       |
|   - Results Page: Ranked table with scores                |
+----------------------------+-----------------------------+
                             | HTTP API calls
+----------------------------v-----------------------------+
|              FLASK BACKEND (Python, Port 5000)            |
|   - REST API endpoints                                    |
|   - File upload handling                                  |
|   - PDF-to-text conversion                                |
|   - Triggers Hadoop jobs via subprocess                    |
|   - Reads MapReduce output from HDFS                      |
+---------+------------------------------+-----------------+
          |                              |
+---------v---------+      +-------------v-----------------+
|      HDFS         |      |    HADOOP MAPREDUCE            |
|  /resume_system   |      |                                |
|  +-- /resumes/    |<---->|  Mapper: Extract keywords      |
|  +-- /jd/         |      |          & compute TF          |
|  +-- /output/     |      |  Reducer: Compute TF-IDF       |
|                   |      |           & rank scores         |
+-------------------+      +--------------------------------+
```

### Tech Stack
| Layer      | Technology                        | Why                                    |
|------------|-----------------------------------|----------------------------------------|
| Frontend   | HTML + CSS + Vanilla JS           | Simple, no build tools needed          |
| Backend    | Python Flask (on WSL)             | Easy Hadoop integration via subprocess |
| Processing | Hadoop Streaming (Python scripts) | Avoids Java complexity, uses Python    |
| Storage    | HDFS                              | Distributed storage for resumes        |
| PDF Parse  | pdfplumber                        | Convert PDF resumes to text            |

---

## 3. Project Directory Structure

```
BDA/
|-- PROJECT_PLAN.md              <-- THIS FILE (master reference)
|-- STATUS.md                    <-- Build progress tracker
|
|-- hadoop/                      <-- Hadoop MapReduce jobs (run on WSL)
|   |-- mapper.py                <-- MapReduce Mapper script
|   |-- reducer.py               <-- MapReduce Reducer script
|   |-- run_hadoop_job.sh        <-- Shell script to execute Hadoop job
|   +-- setup_hdfs.sh            <-- HDFS directory setup script
|
|-- backend/                     <-- Flask API server (run on WSL)
|   |-- app.py                   <-- Main Flask application
|   |-- requirements.txt         <-- Python dependencies
|   |-- utils/
|   |   |-- pdf_parser.py        <-- PDF to text conversion
|   |   |-- text_processor.py    <-- Text cleaning & keyword extraction
|   |   +-- hdfs_helper.py       <-- HDFS file operations wrapper
|   +-- uploads/                 <-- Temporary upload directory
|       |-- resumes/
|       +-- jd/
|
|-- frontend/                    <-- Web UI (served by Flask)
|   |-- index.html               <-- Main dashboard page
|   |-- css/
|   |   +-- styles.css           <-- All styles
|   +-- js/
|       +-- app.js               <-- Frontend logic & API calls
|
+-- sample_data/                 <-- Test data for development
    |-- resumes/                 <-- 20-50 sample resumes (.txt)
    |   |-- resume_001.txt
    |   |-- resume_002.txt
    |   +-- ...
    +-- job_descriptions/
        |-- jd_software_engineer.txt
        |-- jd_data_analyst.txt
        +-- ...
```

---

## 4. Implementation Phases

### Phase 1: Sample Data and HDFS Setup
**Goal**: Create test data and set up HDFS directories

- [ ] Generate 20-30 sample resumes (varied skills, experience levels)
- [ ] Create 3-4 sample job descriptions
- [ ] Write `setup_hdfs.sh` to create HDFS directories:
  ```bash
  hdfs dfs -mkdir -p /resume_system/resumes
  hdfs dfs -mkdir -p /resume_system/jd
  hdfs dfs -mkdir -p /resume_system/output
  ```
- [ ] Upload sample data to HDFS and verify

**Files to create**: `sample_data/`, `hadoop/setup_hdfs.sh`

---

### Phase 2: MapReduce Core Logic
**Goal**: Build the Mapper and Reducer for resume-JD matching

#### Mapper (`hadoop/mapper.py`)
- Reads each resume file line by line
- Extracts keywords (lowercase, remove stop words, strip punctuation)
- Emits: `<resume_filename>\t<keyword>\t<count>`

#### Reducer (`hadoop/reducer.py`)
- Receives grouped keywords per resume
- Loads the job description keywords (passed via `-files` or distributed cache)
- Computes similarity score using **weighted keyword matching**:
  - Exact skill match = high weight
  - Partial match = lower weight
  - Experience keywords (years, senior, etc.) = bonus weight
- Emits: `<resume_filename>\t<score>\t<matched_keywords>`

#### Algorithm: Simplified TF-IDF + Keyword Matching
```
Score = SUM(weight_i * tf_i * idf_i)  for each matching keyword

Where:
  tf_i  = frequency of keyword i in resume / total words in resume
  idf_i = log(total_resumes / resumes_containing_keyword_i)
  weight_i = 2.0 for exact skill match, 1.0 for related match
```

#### Testing
- [ ] Test mapper standalone: `cat resume.txt | python mapper.py`
- [ ] Test reducer standalone: `cat mapper_output | sort | python reducer.py`
- [ ] Run on Hadoop: `hadoop/run_hadoop_job.sh`

**Files to create**: `hadoop/mapper.py`, `hadoop/reducer.py`, `hadoop/run_hadoop_job.sh`

---

### Phase 3: Flask Backend API
**Goal**: REST API to bridge the UI and Hadoop

#### API Endpoints
| Method | Endpoint               | Description                          |
|--------|------------------------|--------------------------------------|
| POST   | `/api/upload-resume`   | Upload one or more resumes           |
| POST   | `/api/upload-jd`       | Upload/submit a job description      |
| POST   | `/api/run-screening`   | Trigger Hadoop MapReduce job         |
| GET    | `/api/job-status`      | Check if Hadoop job is still running |
| GET    | `/api/results`         | Get ranked candidate results         |
| GET    | `/api/download-csv`    | Download results as CSV              |

#### Key Implementation Details
- **PDF Handling**: Use `pdfplumber` to extract text from PDF resumes
- **HDFS Integration**: Use `subprocess` to call `hdfs dfs` commands
- **Job Execution**: Use `subprocess` to run `hadoop jar hadoop-streaming.jar ...`
- **Result Parsing**: Read output from HDFS after job completes
- Flask serves the frontend static files too (no separate server needed)

**Files to create**: `backend/app.py`, `backend/requirements.txt`, `backend/utils/*.py`

---

### Phase 4: Web UI Dashboard
**Goal**: Beautiful, functional web interface

#### Pages/Sections
1. **Landing/Dashboard**
   - System overview with stats (total resumes, jobs processed)
   - Quick action buttons: "New Screening", "View Results"

2. **Job Description Input**
   - Text area to paste JD OR upload a JD file
   - Auto-extracted keywords shown as tags
   - "Start Screening" button

3. **Resume Upload**
   - Drag-and-drop zone for multiple resumes
   - File list with upload progress
   - Supported formats: `.txt`, `.pdf`

4. **Results Dashboard**
   - Ranked table: Rank, Candidate Name, Score, Matched Skills, Actions
   - Score visualization (progress bars or charts)
   - Filter by minimum score threshold
   - Download as CSV button
   - Click candidate to see detailed match breakdown

#### Design Requirements
- Dark theme with accent colors (modern, professional)
- Responsive layout
- Loading animations during Hadoop job execution
- Status indicators for job progress

**Files to create**: `frontend/index.html`, `frontend/css/styles.css`, `frontend/js/app.js`

---

### Phase 5: Integration and Polish
**Goal**: Connect everything, test end-to-end, polish UI

- [ ] End-to-end test: Upload resumes -> Submit JD -> Run screening -> View results
- [ ] Error handling for all edge cases
- [ ] Loading states and progress feedback
- [ ] Add "processing" animation while Hadoop job runs
- [ ] Final UI polish and responsiveness
- [ ] Create demo script/walkthrough

**No new files — integration and testing of existing components**

---

## 5. How to Run the Project

### Prerequisites (WSL)
```bash
# Hadoop should be running
start-dfs.sh
start-yarn.sh
jps   # Verify: NameNode, DataNode, ResourceManager, NodeManager

# Python dependencies
cd /mnt/c/Users/Kush\ Tejani/Downloads/BDA/backend
pip install -r requirements.txt
```

### Step-by-Step
```bash
# 1. Set up HDFS directories
bash /mnt/c/Users/Kush\ Tejani/Downloads/BDA/hadoop/setup_hdfs.sh

# 2. Start the Flask backend (serves both API and frontend)
cd /mnt/c/Users/Kush\ Tejani/Downloads/BDA/backend
python app.py

# 3. Open browser on Windows
# Navigate to http://localhost:5000
```

---

## 6. Resume Processing Strategy (Handling Volume)

### Small Scale (less than 100 resumes)
- Single MapReduce job processes all resumes in one pass
- Results available in 30-60 seconds
- No special optimization needed

### Medium Scale (100 - 1,000 resumes)
- Batch upload resumes to HDFS
- MapReduce automatically distributes across available DataNodes
- Use combiners in MapReduce to reduce network shuffle
- Results in 2-5 minutes

### Large Scale (1,000+ resumes)
- Split resumes into HDFS blocks (128MB default)
- Increase mapper count via `mapreduce.job.maps`
- Use multiple reducer tasks
- Consider adding more DataNodes (multi-node cluster)

### Current Setup (Pseudo-distributed, 1 node)
- Can comfortably handle **500-1000 resumes**
- Processing time: 1-5 minutes depending on resume size
- Bottleneck is single machine, not Hadoop itself

---

## 7. For AI Models — Context and Instructions

> **If you are an AI model picking up this project:**
>
> 1. **Read this file first** — it is the master plan
> 2. **Check `STATUS.md`** — it tracks what has been built and what is pending
> 3. **Check the directory structure** — see what files exist vs. what is planned
> 4. **The user runs Hadoop on WSL** (Ubuntu on Windows)
>    - All Hadoop/Flask commands run in WSL terminal
>    - File paths use `/mnt/c/Users/Kush Tejani/Downloads/BDA/` in WSL
>    - Or `c:\Users\Kush Tejani\Downloads\BDA\` on Windows side
> 5. **Python is preferred** over Java for MapReduce (using Hadoop Streaming)
> 6. **The frontend is vanilla** — no React, no npm, just HTML/CSS/JS
> 7. **Key decisions already made**:
>    - TF-IDF + weighted keyword matching for scoring
>    - Flask backend on WSL (same machine as Hadoop)
>    - Single-page dashboard UI with dark theme
>    - Hadoop Streaming with Python mapper/reducer
> 8. **Start from the first unchecked item in the current phase**
> 9. **After completing work**, update `STATUS.md` with what was done

---

## 8. Key Technical Notes

### Hadoop Streaming Command Template
```bash
hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \
  -files mapper.py,reducer.py,jd_keywords.txt \
  -mapper "python3 mapper.py" \
  -reducer "python3 reducer.py" \
  -input /resume_system/resumes/ \
  -output /resume_system/output/run_$(date +%s)
```

### HDFS Path Convention
```
/resume_system/
+-- resumes/          <-- All uploaded resumes (text format)
+-- jd/               <-- Current job description
+-- output/           <-- MapReduce output (timestamped)
    +-- run_1712345678/
        +-- part-00000  <-- Results file
        +-- _SUCCESS
```

### Scoring Output Format (from Reducer)
```
resume_001.txt    85.4    python,java,machine_learning,sql,3_years
resume_015.txt    72.1    python,sql,data_analysis
resume_003.txt    68.9    java,spring,microservices
```

---

## 9. Dependencies

### Python (backend + hadoop scripts)
```
flask==3.0.*
flask-cors==4.*
pdfplumber==0.10.*
nltk==3.8.*
```

### System (WSL)
```
hadoop 3.x (already installed)
python 3.8+
java 8 or 11 (for Hadoop)
```

---

## 10. Future Enhancements (Out of Scope for Now)
- NLP-based semantic matching (Word2Vec, BERT embeddings)
- Multi-JD screening (screen against multiple positions simultaneously)
- Resume parsing with structured fields (education, experience, projects)
- Email notifications to shortlisted candidates
- User authentication for HR login
- Database storage for historical screening results
