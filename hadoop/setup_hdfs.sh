#!/bin/bash
# HDFS Setup Script for Resume Screening System
# Run this script in WSL after starting Hadoop (start-dfs.sh && start-yarn.sh)

echo "========================================="
echo " Resume Screening System - HDFS Setup"
echo "========================================="

# Create HDFS directories
echo "[1/4] Creating HDFS directories..."
hdfs dfs -mkdir -p /resume_system/resumes
hdfs dfs -mkdir -p /resume_system/jd
hdfs dfs -mkdir -p /resume_system/output

echo "[2/4] Verifying directory structure..."
hdfs dfs -ls /resume_system/

# Detect project root (directory where this script's parent 'hadoop' lives)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

# Upload sample resumes if they exist
SAMPLE_DIR="sample_data/resumes"
if [ -d "$SAMPLE_DIR" ]; then
    echo "[3/4] Uploading sample resumes to HDFS..."
    # Using a loop to handle spaces in filenames correctly
    for f in "$SAMPLE_DIR"/*.txt; do
        [ -e "$f" ] || continue
        hdfs dfs -put -f "$f" /resume_system/resumes/
    done
    echo "Uploaded resumes:"
    hdfs dfs -ls /resume_system/resumes/ | grep ".txt" | wc -l
else
    echo "[3/4] No sample resumes found at $SAMPLE_DIR, skipping upload."
fi

# Upload sample job descriptions if they exist
JD_DIR="sample_data/job_descriptions"
if [ -d "$JD_DIR" ]; then
    echo "[4/4] Uploading sample job descriptions to HDFS..."
    for f in "$JD_DIR"/*.txt; do
        [ -e "$f" ] || continue
        hdfs dfs -put -f "$f" /resume_system/jd/
    done
    echo "Uploaded job descriptions:"
    hdfs dfs -ls /resume_system/jd/ | grep ".txt" | wc -l
else
    echo "[4/4] No sample JDs found at $JD_DIR, skipping upload."
fi

echo ""
echo "========================================="
echo " HDFS Setup Complete!"
echo "========================================="
echo ""
echo "Directory structure:"
hdfs dfs -ls -R /resume_system/ 2>/dev/null | head -40
echo ""
echo "Total resumes: $(hdfs dfs -ls /resume_system/resumes/ 2>/dev/null | grep -c txt)"
echo "Total JDs: $(hdfs dfs -ls /resume_system/jd/ 2>/dev/null | grep -c txt)"
