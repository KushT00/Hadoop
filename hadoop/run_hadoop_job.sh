#!/bin/bash
# Run Hadoop MapReduce Job for Resume Screening
# Usage: bash run_hadoop_job.sh [jd_keywords_file]

# Ensure Hadoop environment is available even in non-interactive shells
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=/usr/local/hadoop
export PATH=$JAVA_HOME/bin:/usr/local/hadoop/bin:/usr/local/hadoop/sbin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

echo "========================================="
echo " Resume Screening - Hadoop MapReduce Job"
echo "========================================="

# Configuration
# Detect project root (directory where this script's parent 'hadoop' lives)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HADOOP_DIR="$PROJECT_DIR/hadoop"
MAPPER="$HADOOP_DIR/mapper.py"
REDUCER="$HADOOP_DIR/reducer.py"
JD_KEYWORDS="${1:-$HADOOP_DIR/jd_keywords.txt}"

# HDFS paths
INPUT_PATH="/resume_system/resumes"
OUTPUT_PATH="/resume_system/output/run_$(date +%s)"

# Find Hadoop Streaming jar
STREAMING_JAR=$(find $HADOOP_HOME/share/hadoop/tools/lib/ -name "hadoop-streaming-*.jar" 2>/dev/null | head -1)

if [ -z "$STREAMING_JAR" ]; then
    echo "ERROR: Could not find hadoop-streaming jar in \$HADOOP_HOME/share/hadoop/tools/lib/"
    echo "HADOOP_HOME is set to: $HADOOP_HOME"
    exit 1
fi

echo "Streaming JAR: $STREAMING_JAR"
echo "Mapper: $MAPPER"
echo "Reducer: $REDUCER"
echo "JD Keywords: $JD_KEYWORDS"
echo "Input: $INPUT_PATH"
echo "Output: $OUTPUT_PATH"
echo ""

# Check if JD keywords file exists
if [ ! -f "$JD_KEYWORDS" ]; then
    echo "ERROR: JD keywords file not found: $JD_KEYWORDS"
    echo "Please provide a jd_keywords.txt file."
    exit 1
fi

# -------------------------------------------------------------------
# WORKAROUND: Hadoop's -files flag cannot handle paths with spaces.
# Copy all required files to a space-free temp directory first.
# -------------------------------------------------------------------
TMP_DIR="/tmp/hadoop_job"
rm -rf "$TMP_DIR"
mkdir -p "$TMP_DIR"

cp "$MAPPER"      "$TMP_DIR/mapper.py"
cp "$REDUCER"     "$TMP_DIR/reducer.py"
cp "$JD_KEYWORDS" "$TMP_DIR/jd_keywords.txt"

MAPPER="$TMP_DIR/mapper.py"
REDUCER="$TMP_DIR/reducer.py"
JD_KEYWORDS="$TMP_DIR/jd_keywords.txt"

echo "Files copied to $TMP_DIR (no spaces in path)"

# Check if input exists on HDFS
echo "Checking HDFS input..."
hdfs dfs -ls $INPUT_PATH > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "ERROR: Input path does not exist on HDFS: $INPUT_PATH"
    echo "Run setup_hdfs.sh first to upload resumes."
    exit 1
fi

RESUME_COUNT=$(hdfs dfs -ls $INPUT_PATH | grep -c "\.txt")
echo "Found $RESUME_COUNT resumes in HDFS"
echo ""

# Run Hadoop Streaming job
echo "Starting MapReduce job..."
echo "-----------------------------------------"

$HADOOP_HOME/bin/hadoop jar "$STREAMING_JAR" \
    -files "$MAPPER","$REDUCER","$JD_KEYWORDS" \
    -mapper "python3 mapper.py" \
    -reducer "python3 reducer.py" \
    -input "$INPUT_PATH" \
    -output "$OUTPUT_PATH"

JOB_STATUS=$?

echo "-----------------------------------------"

# Cleanup temp files
rm -rf "$TMP_DIR"

if [ $JOB_STATUS -eq 0 ]; then
    echo ""
    echo "Job completed successfully!"
    echo "Output path: $OUTPUT_PATH"
    echo ""
    echo "========= RANKED RESULTS ========="
    hdfs dfs -cat "$OUTPUT_PATH/part-*" | sort -t$'\t' -k2 -rn
    echo "==================================="
    echo ""
    
    # Save output path for the backend to read
    echo "$OUTPUT_PATH" > "$HADOOP_DIR/last_output_path.txt"
    echo "Output path saved to: $HADOOP_DIR/last_output_path.txt"
else
    echo ""
    echo "ERROR: Hadoop job failed with status $JOB_STATUS"
    echo "Check Hadoop logs for details."
    exit 1
fi
