import sys
import os
sys.path.append('.')

from pathlib import Path, PurePosixPath
import json
from json.decoder import JSONDecodeError
import hashlib

already_solved = set()

def get_solved_contracts():
    return len(already_solved)

def write_contract_to_RAM_dir(contract_data, base_dir):
    all_dirs = []
    if not os.path.exists(base_dir):
        os.makedirs(base_dir)
    for addr, result in contract_data.items():
        # Write the contract data to a file
        try:
            compiler = result['CompilerVersion']
            if "vyper" in compiler.lower():
                continue
            source_code = result["SourceCode"]
            contract_name = result["ContractName"]
        except KeyError as e:
            print(f"KeyError: {e} in contract data for address {addr}")
            continue
        source_code_hash = hashlib.sha256(source_code.encode()).hexdigest()
        if source_code_hash in already_solved:
            continue
        already_solved.add(source_code_hash)
        dir_name = _extract_contracts_from_etherscan(
            addr, source_code, contract_name, base_dir
        )
        all_dirs.append(dir_name)
    return all_dirs

def _extract_contracts_from_etherscan(addr, source_code, contract_name,  export_dir):
    dict_source_code = None
    try:
        # etherscan might return an object with two curly braces, {{ content }}
        dict_source_code = json.loads(source_code[1:-1])
        assert isinstance(dict_source_code, dict)
        working_dir = _handle_multiple_files_simple(
            dict_source_code, addr, contract_name, export_dir
        )
    except JSONDecodeError:
        try:
            # or etherscan might return an object with single curly braces, { content }
            dict_source_code = json.loads(source_code)
            assert isinstance(dict_source_code, dict)
            working_dir = _handle_multiple_files_simple(
                dict_source_code, addr, contract_name, export_dir
            )
        except JSONDecodeError:
            working_dir = _handle_single_file(source_code, addr, contract_name, export_dir)
    
    return working_dir

def _handle_single_file(
    source_code: str, addr: str, contract_name: str, export_dir) -> str:
    """Handle a result with a single file

    Args:
        source_code (str): source code
        addr (str): contract address
        contract_name (str): contract name
    Returns:
        str: dir containing the source code
    """
    directory = os.path.join(export_dir, addr)
    if not os.path.exists(directory):
        os.makedirs(directory)

    filename = os.path.join(directory, f"{contract_name}.sol")

    with open(filename, "w", encoding="utf8") as file_desc:
        file_desc.write(source_code)

    return directory

def _handle_multiple_files_simple(dict_source_code, addr: str, contract_name: str, export_dir) -> str:
    """
        Handle a result with a multiple files. Generate multiple Solidity files

        Args:
            dict_source_code (Dict): dict result from etherscan
            addr (str): contract address
            contract_name (str): contract name
        Returns:
            addr
        Raises:
            IOError: if the path is outside of the allowed directory
    """
    directory = os.path.join(export_dir, addr)
    if not os.path.exists(directory):
        os.makedirs(directory)

    if "sources" in dict_source_code:
        # etherscan might return an object with a sources prop, which contains an object with contract names as keys
        source_codes = dict_source_code["sources"]
    else:
        # or etherscan might return an object with contract names as keys
        source_codes = dict_source_code

    for filename, source_code in source_codes.items():
        path_filename = PurePosixPath(filename).name
        if not path_filename.endswith('.sol'):
            continue

        path_filename_disk = Path(directory, path_filename)

        with open(path_filename_disk, "w", encoding="utf8") as file_desc:
            file_desc.write(source_code["content"])

    return directory

if __name__ == "__main__":

    test_ctdata = {
        "0x1234567890abcdef1234567890abcdef12345678": {
            "SourceCode": '{"sources": {"ContractA.sol": {"content": "pragma solidity ^0.8.0; contract ContractA {}"}}}',
            "ContractName": "ContractA",
        },
        "0x1234567890abcdeaaa567890abcdef12345678": {
            "SourceCode": '{"sources": {"ContractB.sol": {"content": "pragma solidity ^0.8.0; contract ContractB {}"}}}',
            "ContractName": "ContractA",
        },
        "0x12345678900bcdef1234567890abcdef12345678": {
            "SourceCode": '{"sources": {"ContractA.sol": {"content": "pragma solidity ^0.8.0; contract ContractA {}"}}}',
            "ContractName": "ContractA",
        },
    }

    write_contract_to_RAM_dir(test_ctdata, "/dev/shm/ramdisk/123")