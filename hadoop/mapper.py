#!/usr/bin/env python3
"""
MapReduce Mapper for Resume Screening System
=============================================
Reads resume text files and extracts keywords with their frequencies.
Designed to run via Hadoop Streaming.

Input:  Lines of text from resume files (stdin)
Output: resume_filename\tkeyword\tcount  (stdout, tab-separated)

Usage (standalone test):
    cat resume.txt | python3 mapper.py

Usage (Hadoop Streaming):
    Automatically invoked by Hadoop via -mapper flag
"""

import sys
import os
import re
import string

# Common English stop words to filter out
STOP_WORDS = {
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
    'could', 'should', 'may', 'might', 'shall', 'can', 'need', 'dare',
    'ought', 'used', 'i', 'me', 'my', 'myself', 'we', 'our', 'ours',
    'ourselves', 'you', 'your', 'yours', 'yourself', 'yourselves', 'he',
    'him', 'his', 'himself', 'she', 'her', 'hers', 'herself', 'it', 'its',
    'itself', 'they', 'them', 'their', 'theirs', 'themselves', 'what',
    'which', 'who', 'whom', 'this', 'that', 'these', 'those', 'am', 'is',
    'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'having', 'do', 'does', 'did', 'doing', 'a', 'an', 'the', 'and', 'but',
    'if', 'or', 'because', 'as', 'until', 'while', 'of', 'at', 'by', 'for',
    'with', 'about', 'against', 'between', 'through', 'during', 'before',
    'after', 'above', 'below', 'to', 'from', 'up', 'down', 'in', 'out',
    'on', 'off', 'over', 'under', 'again', 'further', 'then', 'once',
    'here', 'there', 'when', 'where', 'why', 'how', 'all', 'both', 'each',
    'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not',
    'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'can',
    'will', 'just', 'don', 'should', 'now', 'also', 'using', 'including',
    'worked', 'working', 'work', 'experience', 'years', 'year', 'developed',
    'managed', 'implemented', 'built', 'created', 'designed', 'led',
    'performed', 'conducted', 'assisted', 'participated', 'collaborated',
    'strong', 'good', 'excellent', 'skills', 'skill', 'responsible',
    'team', 'teams', 'project', 'projects', 'company', 'role', 'present',
    'based', 'across', 'multiple', 'various', 'new', 'including', 'well',
    'ensure', 'ensured', 'used'
}

# Technical skills that should be kept as multi-word terms
COMPOUND_SKILLS = {
    'machine learning': 'machine_learning',
    'deep learning': 'deep_learning',
    'data science': 'data_science',
    'data analysis': 'data_analysis',
    'data engineering': 'data_engineering',
    'data visualization': 'data_visualization',
    'natural language processing': 'nlp',
    'computer vision': 'computer_vision',
    'rest api': 'rest_api',
    'rest apis': 'rest_api',
    'restful api': 'rest_api',
    'restful apis': 'rest_api',
    'spring boot': 'spring_boot',
    'spring mvc': 'spring_mvc',
    'power bi': 'power_bi',
    'ci cd': 'ci_cd',
    'ci/cd': 'ci_cd',
    'unit testing': 'unit_testing',
    'web scraping': 'web_scraping',
    'big data': 'big_data',
    'api gateway': 'api_gateway',
    'cloud computing': 'cloud_computing',
    'test automation': 'test_automation',
    'performance testing': 'performance_testing',
    'agile methodology': 'agile',
    'node.js': 'nodejs',
    'node js': 'nodejs',
    'next.js': 'nextjs',
    'react.js': 'react',
    'vue.js': 'vuejs',
    'express.js': 'express',
    'a/b testing': 'ab_testing',
}


def clean_text(text):
    """Clean and normalize text, preserving compound skills."""
    text = text.lower().strip()
    
    # Replace compound skills with their unified tokens
    for compound, unified in COMPOUND_SKILLS.items():
        text = text.replace(compound, unified)
    
    return text


def extract_keywords(text):
    """Extract meaningful keywords from text."""
    # Clean the text
    text = clean_text(text)
    
    # Replace punctuation (but keep underscores for compound skills)
    text = re.sub(r'[^\w\s]', ' ', text)
    
    # Split into words
    words = text.split()
    
    # Filter and count keywords
    keyword_counts = {}
    for word in words:
        word = word.strip().lower()
        
        # Skip empty, stop words, pure numbers, and very short words
        if not word or word in STOP_WORDS or len(word) < 2:
            continue
        
        # Skip pure numbers (but keep things like "3years", "python3")
        if word.isdigit():
            continue
        
        keyword_counts[word] = keyword_counts.get(word, 0) + 1
    
    return keyword_counts


def main():
    """Main mapper function - reads from stdin, writes to stdout."""
    # Get the input filename from environment (set by Hadoop Streaming)
    # In Hadoop Streaming, map_input_file gives us the HDFS path
    input_file = os.environ.get('mapreduce_map_input_file', 
                 os.environ.get('map_input_file', 'unknown_resume'))
    
    # Extract just the filename from the path
    resume_name = os.path.basename(input_file)
    
    # Read all lines for this input split
    text_content = ""
    for line in sys.stdin:
        text_content += line
    
    # Extract keywords and their counts
    keyword_counts = extract_keywords(text_content)
    
    # Emit: resume_name \t keyword \t count
    for keyword, count in keyword_counts.items():
        print(f"{resume_name}\t{keyword}\t{count}")


if __name__ == "__main__":
    main()
