
def extract_version_from_tag(tag):
    ...

def extract_version_from_pragma(pragma):
    # pragma solidity ^0.4.0 extracts 0.4.0;
    pragma = pragma.split(' ')
    versions = pragma[2:]
    return " ".join(versions)