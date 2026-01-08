"""
Text chunking service for artifact processing
Implements deterministic chunking with page/timecode preservation
"""
import tiktoken
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

# Default encoding for token counting
ENCODING = tiktoken.get_encoding("cl100k_base")


@dataclass
class Chunk:
    """Represents a text chunk with provenance"""
    index: int
    text: str
    token_count: int
    start_char: int
    end_char: int
    page_number: Optional[int] = None
    timecode_start: Optional[str] = None
    timecode_end: Optional[str] = None


def count_tokens(text: str) -> int:
    """Count tokens in text using tiktoken"""
    return len(ENCODING.encode(text))


def extract_page_markers(text: str) -> List[Tuple[int, int]]:
    """
    Extract page markers from text.
    Returns list of (page_number, char_position) tuples.
    Supports formats like [Page 1], --- Page 1 ---, etc.
    """
    patterns = [
        r'\[Page\s*(\d+)\]',
        r'---\s*Page\s*(\d+)\s*---',
        r'\n\s*Page\s*(\d+)\s*\n',
        r'\f',  # Form feed (PDF page break)
    ]
    
    markers = []
    page_num = 1
    
    for pattern in patterns[:3]:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            markers.append((int(match.group(1)), match.start()))
    
    # Handle form feeds
    for match in re.finditer(r'\f', text):
        markers.append((page_num, match.start()))
        page_num += 1
    
    markers.sort(key=lambda x: x[1])
    return markers


def extract_timecode_markers(text: str) -> List[Tuple[str, int]]:
    """
    Extract timecode markers from transcript text.
    Returns list of (timecode, char_position) tuples.
    Supports formats like [00:01:23], (01:23:45), etc.
    """
    patterns = [
        r'\[(\d{1,2}:\d{2}:\d{2})\]',
        r'\((\d{1,2}:\d{2}:\d{2})\)',
        r'\[(\d{1,2}:\d{2})\]',
        r'\((\d{1,2}:\d{2})\)',
    ]
    
    markers = []
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            markers.append((match.group(1), match.start()))
    
    markers.sort(key=lambda x: x[1])
    return markers


def get_page_at_position(position: int, page_markers: List[Tuple[int, int]]) -> Optional[int]:
    """Get the page number at a given character position"""
    if not page_markers:
        return None
    
    current_page = 1
    for page_num, marker_pos in page_markers:
        if marker_pos > position:
            break
        current_page = page_num
    
    return current_page


def get_timecode_at_position(position: int, timecode_markers: List[Tuple[str, int]]) -> Optional[str]:
    """Get the timecode at a given character position"""
    if not timecode_markers:
        return None
    
    current_timecode = None
    for timecode, marker_pos in timecode_markers:
        if marker_pos > position:
            break
        current_timecode = timecode
    
    return current_timecode


def chunk_text(
    text: str,
    chunk_size_tokens: int = 1000,
    overlap_tokens: int = 175,
    preserve_sentences: bool = True
) -> List[Chunk]:
    """
    Split text into chunks with specified size and overlap.
    
    Args:
        text: The text to chunk
        chunk_size_tokens: Target tokens per chunk (~1000)
        overlap_tokens: Overlap between chunks (~150-200)
        preserve_sentences: Try to break at sentence boundaries
    
    Returns:
        List of Chunk objects with provenance information
    """
    if not text or not text.strip():
        return []
    
    # Extract markers for provenance
    page_markers = extract_page_markers(text)
    timecode_markers = extract_timecode_markers(text)
    
    chunks = []
    tokens = ENCODING.encode(text)
    total_tokens = len(tokens)
    
    if total_tokens == 0:
        return []
    
    # Calculate step size (chunk_size - overlap)
    step_size = max(1, chunk_size_tokens - overlap_tokens)
    
    chunk_index = 0
    start_token = 0
    
    while start_token < total_tokens:
        end_token = min(start_token + chunk_size_tokens, total_tokens)
        
        # Decode chunk text
        chunk_tokens = tokens[start_token:end_token]
        chunk_text = ENCODING.decode(chunk_tokens)
        
        # Calculate character positions
        start_char = len(ENCODING.decode(tokens[:start_token]))
        end_char = start_char + len(chunk_text)
        
        # Try to preserve sentence boundaries if not at end
        if preserve_sentences and end_token < total_tokens:
            # Look for sentence boundary within last 20% of chunk
            search_start = int(len(chunk_text) * 0.8)
            sentence_ends = [
                m.end() for m in re.finditer(r'[.!?]\s+', chunk_text[search_start:])
            ]
            if sentence_ends:
                # Adjust to sentence boundary
                boundary = search_start + sentence_ends[-1]
                chunk_text = chunk_text[:boundary].strip()
                end_char = start_char + len(chunk_text)
        
        # Get provenance info
        page_num = get_page_at_position(start_char, page_markers)
        timecode_start = get_timecode_at_position(start_char, timecode_markers)
        timecode_end = get_timecode_at_position(end_char, timecode_markers)
        
        chunk = Chunk(
            index=chunk_index,
            text=chunk_text.strip(),
            token_count=count_tokens(chunk_text),
            start_char=start_char,
            end_char=end_char,
            page_number=page_num,
            timecode_start=timecode_start,
            timecode_end=timecode_end
        )
        
        chunks.append(chunk)
        chunk_index += 1
        
        # Move to next chunk position
        start_token += step_size
        
        # Safety: avoid infinite loop
        if start_token >= total_tokens - overlap_tokens and end_token >= total_tokens:
            break
    
    logger.info(f"Created {len(chunks)} chunks from {total_tokens} tokens")
    return chunks


def chunk_artifact_to_dicts(
    artifact_id: str,
    text: str,
    chunk_size_tokens: int = 1000,
    overlap_tokens: int = 175
) -> List[Dict]:
    """
    Chunk text and return as list of dicts ready for database insertion.
    """
    chunks = chunk_text(text, chunk_size_tokens, overlap_tokens)
    
    return [
        {
            "artifact_id": artifact_id,
            "chunk_index": chunk.index,
            "text": chunk.text,
            "token_count": chunk.token_count,
            "start_char": chunk.start_char,
            "end_char": chunk.end_char,
            "page_number": chunk.page_number,
            "timecode_start": chunk.timecode_start,
            "timecode_end": chunk.timecode_end
        }
        for chunk in chunks
    ]
