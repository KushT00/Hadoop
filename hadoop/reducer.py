#!/usr/bin/env python3
"""
MapReduce Reducer for Resume Screening System
==============================================
Aggregates keyword data per resume and computes similarity scores
against the job description keywords.

Input:  resume_filename\tkeyword\tcount  (sorted by resume_filename, from mapper)
Output: resume_filename\tscore\tmatched_keywords  (tab-separated)

The job description keywords file (jd_keywords.txt) is passed via Hadoop's
-files option and should be in the working directory.

Usage (standalone test):
    cat mapper_output | sort | python3 reducer.py

Usage (Hadoop Streaming):
    Automatically invoked by Hadoop via -reducer flag
"""

import sys
import os
import math
import json


def load_jd_keywords(jd_file="jd_keywords.txt"):
    """
    Load job description keywords and their weights.
    
    The jd_keywords.txt file format:
    keyword\tweight
    
    Where weight is:
      - 2.0 for required/critical skills
      - 1.5 for preferred skills  
      - 1.0 for general/nice-to-have
    """
    jd_keywords = {}
    
    try:
        with open(jd_file, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                parts = line.split('\t')
                if len(parts) >= 2:
                    keyword = parts[0].strip().lower()
                    weight = float(parts[1].strip())
                    jd_keywords[keyword] = weight
                elif len(parts) == 1:
                    keyword = parts[0].strip().lower()
                    jd_keywords[keyword] = 1.0
    except FileNotFoundError:
        # If no JD keywords file, try to read from environment
        jd_text = os.environ.get('JD_KEYWORDS', '')
        if jd_text:
            for kw in jd_text.split(','):
                kw = kw.strip().lower()
                if kw:
                    jd_keywords[kw] = 1.5
        else:
            sys.stderr.write("WARNING: jd_keywords.txt not found and JD_KEYWORDS env not set.\n")
            sys.stderr.write("Using empty keyword list - all scores will be 0.\n")
    
    return jd_keywords


def compute_score(resume_keywords, jd_keywords, total_resumes=25, resume_keyword_doc_freq=None):
    """
    Compute similarity score between a resume and job description.
    
    Algorithm: Weighted TF-IDF + Keyword Matching
    
    Score = SUM(weight_i * tf_i * idf_boost) for each matching keyword
    
    The score is normalized to 0-100 range.
    """
    if not jd_keywords:
        return 0.0, []
    
    total_words_in_resume = sum(resume_keywords.values())
    if total_words_in_resume == 0:
        return 0.0, []
    
    score = 0.0
    matched = []
    
    for jd_keyword, weight in jd_keywords.items():
        # Check for exact match
        if jd_keyword in resume_keywords:
            tf = resume_keywords[jd_keyword] / total_words_in_resume
            
            # IDF boost - keywords that appear less frequently across resumes get higher score
            doc_freq = 1
            if resume_keyword_doc_freq and jd_keyword in resume_keyword_doc_freq:
                doc_freq = resume_keyword_doc_freq[jd_keyword]
            idf = math.log(1 + total_resumes / (1 + doc_freq))
            
            keyword_score = weight * tf * idf * 1000  # Scale up
            score += keyword_score
            matched.append(jd_keyword)
        else:
            # Check for partial matches (e.g., "python" in "python3")
            for resume_kw, count in resume_keywords.items():
                if jd_keyword in resume_kw or resume_kw in jd_keyword:
                    if len(min(jd_keyword, resume_kw, key=len)) >= 3:  # Minimum 3 chars for partial
                        tf = count / total_words_in_resume
                        keyword_score = weight * 0.5 * tf * 500  # Half weight for partial
                        score += keyword_score
                        if resume_kw not in matched and jd_keyword not in matched:
                            matched.append(f"{resume_kw}~{jd_keyword}")
                        break
    
    # Normalize score to 0-100
    max_possible = sum(jd_keywords.values()) * 2  # Rough upper bound
    normalized_score = min(100.0, (score / max(max_possible, 1)) * 100)
    
    # Bonus for matching high percentage of required skills
    required_skills = [k for k, v in jd_keywords.items() if v >= 2.0]
    if required_skills:
        matched_required = sum(1 for sk in required_skills if sk in matched)
        coverage_bonus = (matched_required / len(required_skills)) * 20
        normalized_score = min(100.0, normalized_score + coverage_bonus)
    
    return round(normalized_score, 2), matched


def main():
    """Main reducer function - reads sorted mapper output, computes scores."""
    jd_keywords = load_jd_keywords()
    
    if jd_keywords:
        sys.stderr.write(f"Loaded {len(jd_keywords)} JD keywords\n")
    
    # First pass: collect all keywords per resume
    current_resume = None
    current_keywords = {}
    all_resumes = {}
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        
        parts = line.split('\t')
        if len(parts) != 3:
            continue
        
        resume_name = parts[0]
        keyword = parts[1]
        try:
            count = int(parts[2])
        except ValueError:
            continue
        
        if resume_name != current_resume:
            if current_resume is not None:
                all_resumes[current_resume] = current_keywords.copy()
            current_resume = resume_name
            current_keywords = {}
        
        current_keywords[keyword] = current_keywords.get(keyword, 0) + count
    
    # Don't forget the last resume
    if current_resume is not None:
        all_resumes[current_resume] = current_keywords.copy()
    
    # Compute document frequency for IDF
    doc_freq = {}
    for resume_kws in all_resumes.values():
        for kw in resume_kws:
            doc_freq[kw] = doc_freq.get(kw, 0) + 1
    
    total_resumes = len(all_resumes)
    
    # Compute scores for each resume
    results = []
    for resume_name, keywords in all_resumes.items():
        score, matched = compute_score(keywords, jd_keywords, total_resumes, doc_freq)
        results.append((resume_name, score, matched))
    
    # Sort by score (descending)
    results.sort(key=lambda x: x[1], reverse=True)
    
    # Output ranked results
    for resume_name, score, matched in results:
        matched_str = ','.join(matched) if matched else 'none'
        print(f"{resume_name}\t{score}\t{matched_str}")


if __name__ == "__main__":
    main()
