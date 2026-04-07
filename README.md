# 🚀 Hadoop Resume Screening System

A distributed resume screening and candidate ranking system built with **Apache Hadoop MapReduce**, **Flask**, and a modern web UI.

Upload job descriptions and resumes — the system uses Hadoop Streaming to run a Python MapReduce job across all resumes and ranks candidates by keyword match score.

---

## 📋 Table of Contents

- [Architecture Overview](#architecture-overview)
- [Prerequisites](#prerequisites)
- [Part 1 — Hadoop Setup on Ubuntu (WSL)](#part-1--hadoop-setup-on-ubuntu-wsl)
- [Part 2 — Project Setup](#part-2--project-setup)
- [Part 3 — Running the Application](#part-3--running-the-application)
- [Usage Guide](#usage-guide)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

---

## Architecture Overview

```
Web Browser (UI)
      │
      ▼
Flask Backend (Windows/PowerShell)
      │
      ├── Upload Resume → Pipes bytes → WSL /tmp → HDFS /resume_system/resumes/
      ├── Upload JD    → Extracts keywords → jd_keywords.txt
      └── Run Job      → WSL bash run_hadoop_job.sh
                                │
                                ▼
                     Hadoop MapReduce (WSL/Ubuntu)
                     mapper.py → scorer → reducer.py
                                │
                                ▼
                     Results in HDFS → Flask reads → UI renders ranked table
```

---

## Prerequisites

| Tool | Where |
|------|-------|
| Windows 10/11 | Host OS |
| WSL 2 with Ubuntu | Windows Subsystem for Linux |
| Java 8 (OpenJDK) | Inside WSL |
| Apache Hadoop 3.x | Inside WSL |
| Python 3.8+ | Windows (for Flask) |
| Python 3.x | WSL (for MapReduce scripts) |

---

## Part 1 — Hadoop Setup on Ubuntu (WSL)

> Run ALL commands below inside your **Ubuntu WSL terminal**.

### Step 1 — Open WSL Ubuntu

In Windows, press `Win + R`, type `wsl`, press Enter.  
Or open Windows Terminal and select **Ubuntu**.

---

### Step 2 — Update packages & install Java 8

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y openjdk-8-jdk ssh pdsh
```

Verify Java:
```bash
java -version
# Should show: openjdk version "1.8.0_xxx"
```

Set JAVA_HOME (find your exact path):
```bash
ls /usr/lib/jvm/
# You should see: java-8-openjdk-amd64
```

---

### Step 3 — Download & install Apache Hadoop

```bash
# Download Hadoop 3.3.6 (stable)
cd /usr/local
sudo wget https://downloads.apache.org/hadoop/common/hadoop-3.3.6/hadoop-3.3.6.tar.gz

# Extract
sudo tar -xzf hadoop-3.3.6.tar.gz

# Rename for convenience
sudo mv hadoop-3.3.6 hadoop

# Fix ownership
sudo chown -R $USER:$USER /usr/local/hadoop

# Clean up archive
sudo rm hadoop-3.3.6.tar.gz
```

---

### Step 4 — Configure environment variables

```bash
nano ~/.bashrc
```

Add these lines at the **bottom** of the file:

```bash
# ─── Hadoop Environment ───────────────────────────────────
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=/usr/local/hadoop
export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop
export PATH=$PATH:$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin
export HADOOP_OPTS="-Djava.library.path=$HADOOP_HOME/lib/native"
```

Save with `Ctrl+O`, `Enter`, `Ctrl+X`.

Apply changes:
```bash
source ~/.bashrc
```

Verify:
```bash
hadoop version
# Should print: Hadoop 3.3.6
```

---

### Step 5 — Configure Hadoop XML files

**5a. Set JAVA_HOME for Hadoop daemon:**
```bash
nano /usr/local/hadoop/etc/hadoop/hadoop-env.sh
```
Find the line `# export JAVA_HOME=` and replace it with:
```bash
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
```

---

**5b. Configure core-site.xml (NameNode address):**
```bash
nano /usr/local/hadoop/etc/hadoop/core-site.xml
```
Replace the entire file content with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>fs.defaultFS</name>
        <value>hdfs://localhost:9000</value>
    </property>
    <property>
        <name>hadoop.tmp.dir</name>
        <value>/tmp/hadoop-${user.name}</value>
    </property>
</configuration>
```

---

**5c. Configure hdfs-site.xml (replication factor):**
```bash
nano /usr/local/hadoop/etc/hadoop/hdfs-site.xml
```
Replace content with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>dfs.replication</name>
        <value>1</value>
    </property>
    <property>
        <name>dfs.namenode.name.dir</name>
        <value>/usr/local/hadoop/data/namenode</value>
    </property>
    <property>
        <name>dfs.datanode.data.dir</name>
        <value>/usr/local/hadoop/data/datanode</value>
    </property>
</configuration>
```

---

**5d. Configure mapred-site.xml:**
```bash
nano /usr/local/hadoop/etc/hadoop/mapred-site.xml
```
Replace content with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>mapreduce.framework.name</name>
        <value>yarn</value>
    </property>
    <property>
        <name>mapreduce.application.classpath</name>
        <value>$HADOOP_HOME/share/hadoop/mapreduce/*:$HADOOP_HOME/share/hadoop/mapreduce/lib/*</value>
    </property>
</configuration>
```

---

**5e. Configure yarn-site.xml:**
```bash
nano /usr/local/hadoop/etc/hadoop/yarn-site.xml
```
Replace content with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>yarn.nodemanager.aux-services</name>
        <value>mapreduce_shuffle</value>
    </property>
    <property>
        <name>yarn.nodemanager.env-whitelist</name>
        <value>JAVA_HOME,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,HADOOP_CONF_DIR,CLASSPATH_PREPEND_DISTCACHE,HADOOP_YARN_HOME,HADOOP_HOME,PATH,LANG,TZ,HADOOP_MAPRED_HOME</value>
    </property>
</configuration>
```

---

### Step 6 — Setup SSH (required by Hadoop)

```bash
# Generate SSH key (press Enter 3 times for defaults)
ssh-keygen -t rsa -P '' -f ~/.ssh/id_rsa

# Authorize it
cat ~/.ssh/id_rsa.pub >> ~/.ssh/authorized_keys
chmod 0600 ~/.ssh/authorized_keys

# Test SSH to localhost (type 'yes' when prompted, then Ctrl+C)
ssh localhost
```

---

### Step 7 — Format the NameNode & start Hadoop

```bash
# Create data directories
mkdir -p /usr/local/hadoop/data/namenode
mkdir -p /usr/local/hadoop/data/datanode

# Format the NameNode (ONLY do this once!)
hdfs namenode -format

# Start HDFS
start-dfs.sh

# Start YARN
start-yarn.sh

# Verify all daemons are running
jps
```

You should see:
```
NameNode
DataNode
SecondaryNameNode
ResourceManager
NodeManager
```

---

### Step 8 — Setup HDFS directories for this project

```bash
# Navigate to project directory
cd /mnt/c/Users/<YourName>/Downloads/BDA

# Run the setup script
bash hadoop/setup_hdfs.sh
```

> **Note:** Replace `<YourName>` with your Windows username.

---

### Step 9 — Verify Hadoop Web UIs (optional)

| UI | URL |
|----|-----|
| HDFS NameNode | http://localhost:9870 |
| YARN ResourceManager | http://localhost:8088 |

---

## Part 2 — Project Setup

### On Windows (PowerShell)

```powershell
# Clone the repo
git clone https://github.com/KushT00/Hadoop.git
cd Hadoop

# Create Python virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt
```

---

## Part 3 — Running the Application

### Every time you restart your PC:

**1. Start Hadoop in WSL (Ubuntu terminal):**
```bash
start-dfs.sh && start-yarn.sh
jps   # verify daemons are running
```

**2. Start Flask in PowerShell:**
```powershell
cd C:\path\to\BDA
python backend/app.py
```

**3. Open browser:**
```
http://127.0.0.1:5000
```

---

## Usage Guide

1. **Paste Job Description** — paste the JD text and click **"Sync Job Requirements"**
2. **Upload Resumes** — drag & drop `.txt` or `.pdf` resume files, click **"Upload & Process for HDFS"**
3. **Run Screening** — click **"⚡ Run Hadoop Screening Job"** and wait ~30 seconds
4. **View Results** — candidates appear ranked by match score with matched keywords shown
5. **Clear Data** — use **"🗑 Clear All HDFS Data"** to wipe stored resumes and start fresh

---

## Project Structure

```
BDA/
├── backend/
│   ├── app.py                  # Flask server (API endpoints)
│   ├── requirements.txt
│   └── utils/
│       ├── hdfs_helper.py      # HDFS operations via WSL subprocess
│       ├── pdf_parser.py       # PDF → TXT conversion
│       └── text_processor.py   # Text cleaning & tokenization
├── frontend/
│   ├── index.html
│   ├── css/styles.css
│   └── js/app.js
├── hadoop/
│   ├── mapper.py               # MapReduce mapper (keyword scorer)
│   ├── reducer.py              # MapReduce reducer (aggregator)
│   ├── run_hadoop_job.sh       # Hadoop Streaming job launcher
│   ├── setup_hdfs.sh           # One-time HDFS directory setup
│   └── jd_keywords.txt         # Generated from uploaded JD
└── sample_data/
    ├── resumes/                # 25 sample resumes
    └── job_descriptions/       # 4 sample JDs
```

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `hdfs: command not found` | Run `source ~/.bashrc` or add Hadoop to PATH |
| `Connection refused` | Hadoop isn't running — run `start-dfs.sh && start-yarn.sh` |
| `No such file or directory` on WSL path | Known WSL `/mnt/c/` spaces issue — handled automatically by the app |
| `NameNode is in safe mode` | Wait 30 seconds, or run `hdfs dfsadmin -safemode leave` |
| `Illegal character in path` | Space in script path — scripts are auto-copied to `/tmp/` |
| Port 9000 or 9870 already in use | Stop old Hadoop: `stop-dfs.sh && stop-yarn.sh`, then restart |

---

## Tech Stack

- **Apache Hadoop 3.3.6** — Distributed storage (HDFS) + MapReduce
- **Python 3** — MapReduce scripts (mapper.py, reducer.py)
- **Flask** — REST API backend
- **WSL 2 Ubuntu** — Runs Hadoop on Windows
- **Vanilla JS + CSS** — Modern glassmorphism UI

---

*Built for Big Data Analytics coursework — demonstrates distributed keyword-based resume screening using Hadoop Streaming. 🎓*
