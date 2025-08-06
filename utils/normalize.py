import re

def nomarlize_code(text):
    text = remove_comments(text)
    text = remove_refined_var_types(text)
    text = remove_emit_statement(text)
    text = remove_unchecked(text)
    return ''.join(text.replace('\n', '').replace('\r', '').replace('\t', '').replace('{', '').replace('}', '').split(' ')).lower()

def remove_comments(solidity_code):
    # Remove single line comments
    solidity_code = re.sub(r'//.*\n', '', solidity_code)
    # Remove multi-line comments
    solidity_code = re.sub(r'/\*.*?\*/', '', solidity_code, flags=re.DOTALL)
    return solidity_code

def remove_license_pragma_and_imports(solidity_code):
    # Remove license, pragma and import statements
    # Remove license
    solidity_code = re.sub(r'^\s*\/\/\s*SPDX-License-Identifier.*\n', '', solidity_code)
    # Remove pragma
    solidity_code = re.sub(r'^\s*pragma\s+solidity\s.*\n', '', solidity_code)
    # Remove import statements
    solidity_code = re.sub(r'^\s*import\s.*\n', '', solidity_code)
    return solidity_code

def remove_emit_statement(text: str) -> str:
    """
    Removes the emit statements from the text
    """
    EMIT_RE = r'emit\s+\w+\(.*\);'
    return re.sub(EMIT_RE, '', text)

def remove_refined_var_types(text: str) -> str:
    UINT_RE = 'uint[0-9]+'
    INT_RE = 'int[0-9]+'
    BYTE_RE = 'bytes[0-9]+'
    # relace to generic types
    text = re.sub(UINT_RE, 'uint', text)
    text = re.sub(INT_RE, 'int', text)
    text = re.sub(BYTE_RE, 'bytes', text)
    return text

def remove_unchecked(text: str) -> str:
    """
    Removes the unchecked statements from the text
    """
    return text.replace('unchecked', '')


if __name__ == '__main__':
    text = """
    pragma solidity ^0.8.0;
    contract A {
        function foo() public {
            int32 b = 2;
            uint256 a = 1;
            unchecked {
                emit Transfer(msg.sender, msg.value, "xxxx");
            }
            aaaaa;
            vsaaa;
            require(c / a == b, errorMessage, "xxxx");
        }
    }
    """
    print(nomarlize_code(text))