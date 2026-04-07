import re
import string

# Stop words list (subset of what's in mapper.py for consistency)
STOP_WORDS = {
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
    'could', 'should', 'may', 'might', 'shall', 'can', 'i', 'me', 'my', 
    'we', 'our', 'you', 'your', 'he', 'him', 'his', 'she', 'her', 'it', 
    'its', 'they', 'them', 'their', 'what', 'which', 'who', 'whom', 
    'this', 'that', 'these', 'those', 'am'
}

def clean_text(text):
    """
    Basic text cleaning: lowercase, remove punctuation, remove stop words.
    """
    # Lowercase
    text = text.lower()
    # Remove punctuation
    text = text.translate(str.maketrans('', '', string.punctuation))
    # Split into words
    words = text.split()
    # Remove stop words
    filtered_words = [word for word in words if word not in STOP_WORDS and len(word) > 1]
    
    return " ".join(filtered_words)

def extract_keywords_from_jd(jd_text):
    """
    Extracts a list of keywords from a job description.
    This can be used to generate the jd_keywords.txt file for Hadoop.
    """
    cleaned = clean_text(jd_text)
    words = cleaned.split()
    # Use a set to get unique keywords
    keywords = list(set(words))
    # Filter out common non-skill words (simple heuristic)
    # In a real app, we might use a predefined skill dictionary
    return keywords
