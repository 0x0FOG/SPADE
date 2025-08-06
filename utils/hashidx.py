# calculate Locality Sensitive Hash (LSH) for a given dataset

import tlsh
import hashlib

def compute_hash(data):
    """
    Compute the tlsh hash for a given dataset
    """
    return compute_md5(data)

def compute_md5(data):
    """
    Compute the md5 hash for a given dataset
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.md5(data).hexdigest()

def compute_tlsh(data):
    """
    Compute the tlsh hash for a given dataset
    """
    tlsh_hash = tlsh.forcehash(data)
    return tlsh_hash

def compute_diffxlen(hash1, hash2):
    """
    Compute the difference between two hashes
    """
    return tlsh.diffxlen(hash1, hash2)

# def compute_content_hash(data):
#     """_summary_
#     compute md5 hash of the data
#     """
#     if isinstance(data, str):
#         data = data.encode('utf-8')
#     return hashlib.md5(data).hexdigest()

def compute_content_hash(data):
    """
    Compute the tlsh hash for a given function
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    datahash = compute_tlsh(data)
    if datahash.startswith('T1'):
        datahash = datahash[2:]
    else:
        datahash = hashlib.md5(data).hexdigest()
    return datahash