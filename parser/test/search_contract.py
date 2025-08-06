import os
import json

from tree_sitter_solidity import load_language, parse_node
from tree_sitter import Language, Parser, Tree, Node
from typing import Generator

language = load_language('tree-sitter-solidity', 'solidity')
parser = Parser()
parser.set_language(language)

# parse some code
def parse_code(code):
    return parser.parse(bytes(code, "utf8"))

# get_all_implemented_functions
def get_all_implemented_functions(tree):
    implemented_functions = set()
    cursor = tree.walk()
    visited_children = False
    while True:
        if not visited_children:

            if cursor.node.type == 'function_definition' and cursor.node.parent.parent.type == 'contract_declaration':
                implemented_functions.add(cursor.node.child_by_field_name('name').text)
                
            if not cursor.goto_first_child():
                visited_children = True

        elif cursor.goto_next_sibling():
            visited_children = False
        
        elif not cursor.goto_parent():
            break

    return implemented_functions

must_existed_lexicon = ['propose', 'vote']
full_existed_lexicon = ['propose', 'vote', 'state']
must_result = []
full_result = []
all_cnt = 0


def handle_all_files(path):
    cnt = 0
    files = os.listdir(path)
    files = sorted(files)
    for file in files:
        cnt += 1
        print(f'handle {cnt} File: {file}')
        if file.endswith('.json'):
            handle_one_file_in_code(os.path.join(path, file))
        

def handle_one_file_in_code(json_file_path):
    with open(json_file_path, 'r') as f:
        data = json.loads(f.read())

    for k, v in data.items():
        try:
            source_code = v['SourceCode']
            if source_code.startswith('{{'):
                source_code = source_code[1:-1]
                source_code = json.loads(source_code)
                source_code_dict = source_code['sources']
            
            elif source_code.startswith('{'):
                source_code_dict = json.loads(source_code)
            
            else:
                source_code_dict = {k: {'content': source_code}}

        except Exception as e:
            print(f'Contract {k} has source error')
            continue
        
        try:
            # check keywords
            for file, code in source_code_dict.items():
                file = file.split('/')[-1]
                if file.startswith('I'):
                    continue
                code = code['content']
                tree = parse_code(code)
                functions = list(get_all_implemented_functions(tree))
                functions = [function.decode('utf-8').lower() for function in functions]
                if check_functions(functions, full_existed_lexicon):
                    full_result.append({k:v})
                    all_cnt += 1
                elif check_functions(functions, must_existed_lexicon):
                    must_result.append({k:v})
                    all_cnt += 1
        except:
            pass

def check_functions(functions, base_lexicon):
    return all([
            any([func.endswith(lexicon) for func in functions])
                for lexicon in base_lexicon]
                )

def run():
    handle_all_files('./verifiedContract')
    print(f'All cnt: {all_cnt}')
    with open('full_lex_result.json', 'w') as f:
        f.write(json.dumps(full_result))
    with open('must_lex_result.json', 'w') as f:
        f.write(json.dumps(must_result))

run()