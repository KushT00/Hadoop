from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import subprocess
import time
import uuid

# Utilities
from utils.pdf_parser import convert_pdf_to_txt
from utils.text_processor import clean_text
from utils.hdfs_helper import hdfs_put, hdfs_mkdir, hdfs_ls, hdfs_cat, hdfs_rm_r

app = Flask(__name__, static_folder="../frontend", static_url_path="")
CORS(app)

# Configuration
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
RESUMES_FOLDER = os.path.join(UPLOAD_FOLDER, "resumes")
JD_FOLDER = os.path.join(UPLOAD_FOLDER, "jd")
HADOOP_SCRIPTS_DIR = os.path.join(PROJECT_DIR, "hadoop")

# Ensure upload folders exist
os.makedirs(RESUMES_FOLDER, exist_ok=True)
os.makedirs(JD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Current JD keywords file path
GLOBAL_JD_KEYWORDS_FILE = os.path.join(HADOOP_SCRIPTS_DIR, "jd_keywords.txt")

@app.route("/")
def serve_index():
    """Serves the frontend application."""
    return send_from_directory(app.static_folder, "index.html")

@app.route("/api/upload-resume", methods=["POST"])
def upload_resume():
    """Handles multiple resume uploads (PDF or TXT)."""
    if "resumes" not in request.files:
        return jsonify({"error": "No resumes part"}), 400
    
    files = request.files.getlist("resumes")
    processed_files = []
    
    for file in files:
        if file.filename == "":
            continue
            
        # Save to local temporary storage
        filename = file.filename
        filepath = os.path.join(RESUMES_FOLDER, filename)
        file.save(filepath)
        
        # If it's a PDF, convert to TXT
        if filename.lower().endswith(".pdf"):
            try:
                txt_path = convert_pdf_to_txt(filepath, RESUMES_FOLDER)
                # Use the new TXT filename for HDFS
                filename = os.path.basename(txt_path)
                filepath = txt_path
            except Exception as e:
                print(f"Failed to process PDF {filename}: {e}")
                continue
        
        # Upload to HDFS - hdfs_put returns None on failure
        hdfs_target = f"/resume_system/resumes/{filename}"
        result = hdfs_put(filepath, hdfs_target)
        if result is not None:
            processed_files.append(filename)
        else:
            print(f"HDFS upload failed for {filename}")
        
    failed = len(files) - len(processed_files)
    return jsonify({
        "message": f"Uploaded {len(processed_files)} resumes to HDFS",
        "files": processed_files,
        "failed": failed
    }), 201

@app.route("/api/upload-jd", methods=["POST"])
def upload_jd():
    """Handles job description submission and extracts keywords."""
    jd_text = request.form.get("jd_text")
    if not jd_text:
        return jsonify({"error": "No JD text provided"}), 400
    
    # Simple keyword extraction with weights
    # We'll treat all words as keywords for now, but in a real app, 
    # we'd match against a skill dictionary.
    
    cleaned = clean_text(jd_text)
    words = cleaned.split()
    unique_words = list(set(words))
    
    # Create jd_keywords.txt for Hadoop
    # Word \t Weight
    with open(GLOBAL_JD_KEYWORDS_FILE, "w", encoding="utf-8") as f:
        for word in unique_words:
            # We'll give higher weights if the user bolds or repeats terms (not implemented here)
            # For now, just 1.5 for everything
            f.write(f"{word}\t1.5\n")
    
    return jsonify({"message": "Job description updated", "keywords_count": len(unique_words)}), 200

@app.route("/api/run-screening", methods=["POST"])
def run_screening():
    """Triggers the Hadoop MapReduce job."""
    # The script path in Windows format
    wins_script_path = os.path.join(HADOOP_SCRIPTS_DIR, "run_hadoop_job.sh")
    
    # Translate Windows path to WSL path (C:\\... -> /mnt/c/...)
    # Handle both uppercase and lowercase drive letters
    wsl_script_path = wins_script_path.replace("\\", "/")
    if len(wsl_script_path) >= 2 and wsl_script_path[1] == ":":
        drive = wsl_script_path[0].lower()
        wsl_script_path = f"/mnt/{drive}" + wsl_script_path[2:]
    
    try:
        # Run the Hadoop script via WSL bash (no -l needed; script sets its own env)
        print(f"Executing Hadoop Job: wsl.exe bash {wsl_script_path}")
        
        result = subprocess.run(["wsl.exe", "bash", wsl_script_path], capture_output=True, text=True)
        
        if result.returncode != 0:
            print(f"Hadoop Job Failed Output: {result.stderr}")
            return jsonify({"status": "Failed", "error": result.stderr}), 500
            
        print(f"Hadoop Job Output: {result.stdout}")
        
        # After success, get the output path
        output_data_path = os.path.join(HADOOP_SCRIPTS_DIR, "last_output_path.txt")
        if os.path.exists(output_data_path):
            with open(output_data_path, "r") as f:
                hdfs_output_dir = f.read().strip()
                return jsonify({"status": "Success", "output_dir": hdfs_output_dir}), 200
        else:
            return jsonify({"status": "Error", "message": "Result path file not found"}), 500
            
    except Exception as e:
        print(f"Error running Hadoop Job: {str(e)}")
        return jsonify({"status": "Failed", "error": str(e)}), 500

@app.route("/api/results", methods=["GET"])
def get_results():
    """Reads results from the last MapReduce run in HDFS."""
    output_data_path = os.path.join(HADOOP_SCRIPTS_DIR, "last_output_path.txt")
    if not os.path.exists(output_data_path):
        return jsonify({"error": "No results available yet"}), 404
        
    with open(output_data_path, "r") as f:
        hdfs_output_dir = f.read().strip()
    
    # Read the part file(s)
    results = hdfs_ls(hdfs_output_dir)
    final_data = []
    
    for r in results:
        # Hadoop list format: -rw-r--r--   1 user group 123 2024-04-07 10:00 /path/to/part-00000
        parts = r.split()
        if len(parts) < 8: continue
        path = parts[-1]
        
        if "part-" in path:
            content = hdfs_cat(path)
            if content:
                for line in content.strip().split("\n"):
                    # resume_name \t score \t matched_keywords
                    fields = line.split("\t")
                    if len(fields) >= 2:
                        final_data.append({
                            "candidate": fields[0],
                            "score": float(fields[1]),
                            "matching_skills": fields[2] if len(fields) > 2 else "None"
                        })
    
    # Sort again just in case (highest score first)
    final_data.sort(key=lambda x: x["score"], reverse=True)
    
    return jsonify({"results": final_data}), 200

@app.route("/api/clear-hdfs", methods=["POST"])
def clear_hdfs():
    """Clears all resumes, job descriptions, and output data from HDFS."""
    try:
        # Remove and recreate HDFS directories
        hdfs_rm_r("/resume_system/resumes")
        hdfs_rm_r("/resume_system/output")
        hdfs_rm_r("/resume_system/jd")
        hdfs_mkdir("/resume_system/resumes")
        hdfs_mkdir("/resume_system/output")
        hdfs_mkdir("/resume_system/jd")
        
        # Clean local uploads too
        import shutil
        if os.path.exists(RESUMES_FOLDER):
            shutil.rmtree(RESUMES_FOLDER)
            os.makedirs(RESUMES_FOLDER, exist_ok=True)
        if os.path.exists(JD_FOLDER):
            shutil.rmtree(JD_FOLDER)
            os.makedirs(JD_FOLDER, exist_ok=True)
        
        # Remove last output path file
        last_output = os.path.join(HADOOP_SCRIPTS_DIR, "last_output_path.txt")
        if os.path.exists(last_output):
            os.remove(last_output)
            
        return jsonify({"message": "All HDFS data cleared successfully."}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/hdfs-status", methods=["GET"])
def hdfs_status():
    """Returns the count of resumes currently in HDFS."""
    try:
        results = hdfs_ls("/resume_system/resumes")
        resume_count = len([r for r in results if ".txt" in r])
        return jsonify({"resume_count": resume_count}), 200
    except Exception as e:
        return jsonify({"resume_count": 0}), 200

if __name__ == "__main__":
    # Ensure HDFS system directories are created first
    # This requires setup_hdfs.sh to have been run or equivalent logic
    app.run(host="0.0.0.0", port=5000, debug=True)
