from tree_sitter_solidity import load_language, parse_node
from tree_sitter import Language, Parser, Tree, Node
from typing import Generator

language = load_language('tree-sitter-solidity', 'solidity')
parser = Parser()
parser.set_language(language)

# parse some code
def parse_code(code):
    return parser.parse(bytes(code, "utf8"))


# inspect the AST
def all_possible_method(tree):
    root_node = tree.root_node
    assert root_node.type == 'module'
    assert root_node.start_point == (1, 0)
    assert root_node.end_point == (4, 0)

    function_node = root_node.children[0]
    assert function_node.type == 'function_definition'
    assert function_node.child_by_field_name('name').type == 'identifier'

    function_name_node = function_node.children[1]
    assert function_name_node.type == 'identifier'
    assert function_name_node.start_point == (1, 4)
    assert function_name_node.end_point == (1, 7)

    function_body_node = function_node.child_by_field_name("body")

    if_statement_node = function_body_node.child(0)
    assert if_statement_node.type == "if_statement"

    function_call_node = if_statement_node.child_by_field_name("consequence").child(0).child(0)
    assert function_call_node.type == "call"

    function_call_name_node = function_call_node.child_by_field_name("function")
    assert function_call_name_node.type == "identifier"

    function_call_args_node = function_call_node.child_by_field_name("arguments")
    assert function_call_args_node.type == "argument_list"


    assert root_node.sexp() == (
        "(module "
            "(function_definition "
                "name: (identifier) "
                "parameters: (parameters) "
                "body: (block "
                    "(if_statement "
                        "condition: (identifier) "
                        "consequence: (block "
                            "(expression_statement (call "
                                "function: (identifier) "
                                "arguments: (argument_list))))))))"
    )


def traverse_tree(tree: Tree) -> Generator[Node, None, None]:
    cursor = tree.walk()

    visited_children = False
    while True:
        if not visited_children:
            yield cursor.node
            if not cursor.goto_first_child():
                visited_children = True
        elif cursor.goto_next_sibling():
            visited_children = False
        elif not cursor.goto_parent():
            break


# get_all_function_names
def get_all_function_names(tree):
    function_names = set()
    for node in traverse_tree(tree):
        if node.type == 'function_definition':
            function_names.add(node.child_by_field_name('name').text)
    return function_names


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


def test():
    file_path = '/home/pc/pro/hsc/governance/governance_lib/GovernorAlpha.sol'
    with open(file_path, 'r') as f:
        code = f.read()
    tree = parse_code(code)
    # print(get_all_function_names(tree))
    full_existed_lexicon = ['propose', 'vote', 'state']
    functions = list(get_all_implemented_functions(tree))
    # convert bytes to string
    functions = [function.decode('utf-8').lower() for function in functions]
    print(all([
            any([func.endswith(lexicon) for func in functions])
                for lexicon in full_existed_lexicon])
                )
    # print(list(map(lambda node: node.text, traverse_tree(tree))))

test()