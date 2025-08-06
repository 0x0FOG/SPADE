import sys
sys.path.append('./parser')
import os
import re
from pathlib import Path
from typing import List

from tree_sitter import Language, Parser, Tree, Node, TreeCursor
from typing import Generator
from query import Query

def de2utf(text):
    return text.decode('utf-8')

def match_from_span(node: Node, lines: List) -> str:
    line_start = node.start_point[0]
    line_end = node.end_point[0]
    char_start = node.start_point[1]
    char_end = node.end_point[1]
    if line_start != line_end:
        return '\n'.join([lines[line_start][char_start:]] + lines[line_start+1:line_end] + 
                          [lines[line_end][:char_end]])
    else:
        return lines[line_start][char_start:char_end]


class BaseParser(object):
    """
    Base parser exposes the common interface that we extend per language
    """

    def __init__(self, language: str, query_class_name: str, query_file_path: str, library_loc: str=None):
        self.language = Language(library_loc, language)
        self.parser = Parser()
        self.parser.set_language(self.language)
        self.qclass = Query.fromFile(query_file_path)
        self.QUERIES = self.qclass[query_class_name]
    
    def _run_query_and_get_captures(self, q_name: str, root_node:  Node) -> List:
        """
        Runs a query on the the language and returns the raw spans.

        Sometimes you may need to do to some specilized processing on the returned lines
        Check languane specific codes to see what that can be.
        """
        query = self.language.query(self.QUERIES[q_name])
        captures = query.captures(root_node)
        return captures
    
    def parse_file(self, file_path: str):
        """
        Parses a single file and retunrs True if success
        """
        if not Path(file_path).exists() or not Path(file_path).is_file():
            raise Exception(f"Source file {file_path} not found")
        try:
            with open(file_path, encoding='utf-8') as f:
                blob = f.read()
        except UnicodeDecodeError:
            return False
        self.raw_code = blob
        self.splitted_code = blob.split("\n")
        self.tree :Tree = self.parser.parse(bytes(blob.encode('utf-8')))
        self.root_node :Node = self.tree.root_node
        return True
    
    def parse_code_as_string(self, blob: str):
        """
        parse_code_as_string provides the same functions as parse_file but takes string blob as code 
        instead of a file location.
        """
        
        try:
            self.raw_code = blob
            self.splitted_code = blob.decode('utf-8').split("\n")
            self.tree :Tree = self.parser.parse(bytes(blob.encode('utf-8')))
            self.root_node :Node = self.tree.root_node
            return True
        except UnicodeDecodeError:
            return False
        except AttributeError:
            self.raw_code = blob
            self.splitted_code = blob.split("\n")
            self.tree :Tree = self.parser.parse(bytes(blob.encode('utf-8')))
            self.root_node :Node = self.tree.root_node
            return True

    def sexp(self):
        return self.tree.root_node.sexp()
    
    def reload_queries(self):
        """
        Reloads the query file and the internal data structure.
    
        This is a temporary method and it should not be a part of the API. 
        mainly to dynamically reload the queries while in development for 
        IPython console
        """
        self.qclass.reload()

    def _has_children(self, node: Node) -> bool:
        return len(node.children) > 0
        
    def _walk_recursive(self, cursor: TreeCursor, apply):
        apply(cursor.node)
        for ch in cursor.node.children:
            self._walk_recursive(ch.walk(), apply)
    
    def _reduce_recursive(self, cursor: TreeCursor, reduction, accumulator):
        acc = accumulator
        for ch in cursor.node.children:
            acc = self._reduce_recursive(ch.walk(), reduction, reduction(ch, acc))
        return acc

    def walk(self, apply):
        """
        Iterate over the tree of the parsed code and apply the given 
        """ 
        self._walk_recursive(self.root_node.walk(), apply)
    
    def reduction(self, reduction, neutral):
        """
        Apply a reduction operation over the tree of the parsed code
        """ 
        return self._reduce_recursive(self.root_node.walk(), reduction, reduction(self.root_node, neutral))


class SolParser(BaseParser):
    """
    Solidity parser extends the BaseParser and provides Solidity specific 
    methods and queries
    """
    QUERY_FILE_PATH = Path(__file__).parent / 'queries.yml'
    LibraryLoc = Path(__file__).parent / 'build/my-languages.so'

    def __init__(self):
        super().__init__('solidity', 'solidity_queries', SolParser.QUERY_FILE_PATH, SolParser.LibraryLoc)
        self.def_functions = None

    def get_pragma(self) -> str:
        """
        Returns the pragma statement in the parsed code
        """
        captures = self._run_query_and_get_captures('pragma', self.root_node)
        if len(captures) == 0:
            return None
        return de2utf(captures[0][0].text)

    def get_all_imports_stat(self) -> set:
        """
        Returns all the imports in the parsed code
        """
        captures =  self._run_query_and_get_captures('all_imports', self.root_node)
        return set([c[0].text for c in captures])

    def get_all_imports_tuple(self) -> dict:
        source = {}
        captures =  self._run_query_and_get_captures('all_imports', self.root_node)
        for c in captures:
            source_node = c[0].child_by_field_name('source')
            source_text = de2utf(source_node.text)
            source_text = source_text.strip('"\'')
            imp_names = c[0].children_by_field_name('import_name')
            source[source_text] = [de2utf(i.text) for i in imp_names]
        return source

    def save_all_def_functions(self):
        self.def_functions = self._run_query_and_get_captures('all_functions_and_body', self.root_node)

    def get_all_contract_captures(self) -> set:
        """
        Returns all the contract names in the parsed code
        """
        captures = self._run_query_and_get_captures('all_contracts', self.root_node)
        return captures

    def get_contract_info_from_capture(self, capture) -> str:
        node = capture[0]
        # print(node.sexp())
        contract_name = node.child_by_field_name('name').text
        contract_type = node.child(0).type
        contract_lines = node.end_point[0] - node.start_point[0] + 1
        contract_code = node.text
        return de2utf(contract_name), contract_type, de2utf(contract_code), contract_lines

    def get_all_function_names_from_capture(self, capture):
        # get node:contract name
        type_name = capture[1]
        node = capture[0]
        node_funcs = self._run_query_and_get_captures('all_functions_and_body', node)
        functions = set()
        for func in node_funcs:
            func_node = func[0]
            if type_name == 'fallback':
                func_name = type_name
            else:
                func_name_node = func_node.child_by_field_name('name')
                if func_name_node is None:
                    continue
                func_name = func_name_node.text
            func_code = func[0].text
            implemented = self.check_function_implementation(func_node)
            func_lines = func_node.end_point[0] - func_node.start_point[0] + 1 
            functions.add((de2utf(func_name), de2utf(func_code), implemented, func_lines))
        return functions

    def check_function_implementation(self, func_node) -> bool:
        """
        Check if the function is implemented
        """
        # print(func_node.sexp())
        if func_node.child_by_field_name('body') is None:
            return False
        body_code =  func_node.child_by_field_name('body').text
        body_code = de2utf(body_code)
        body_code = body_code.replace('\n', '').replace('\r', '').replace('\t', '').replace('{', '').replace('}', '')
        if body_code == '':
            return False
        return True 

    def get_all_function_names(self) -> set:
        """
        Returns all the function names in the parsed code
        """
        if self.def_functions is None:
            self.save_all_def_functions()

        functions = set()
        for func in self.def_functions:
            func_node = func[0]
            func_name = func_node.child_by_field_name('name').text
            # contract_name = func_node.parent.parent.child_by_field_name('name').text
            func_body = func[0].text
            func_lines = func_node.end_point[0] - func_node.start_point[0] + 1 
            functions.add((de2utf(func_name), de2utf(func_body), func_lines))
        return functions
    
    def get_function_by_line(self, line: int) -> str:
        """
        Returns the function at the given line
        """
        if self.def_functions is None:
            self.save_all_def_functions()

        for func in self.def_functions:
            func_node = func[0]
            print(self.get_function_signature_from_node(func_node))
            if func_node.start_point[0] <= line <= func_node.end_point[0]:
                return self.get_function_signature_from_node(func_node)
        return None

    def get_functions_by_line_section(self, start_line: int, end_line: int) -> List[str]:
        """
        Returns the functions in the given line section
        """
        if self.def_functions is None:
            self.save_all_def_functions()

        functions = []
        for func in self.def_functions:
            func_node = func[0]
            if self.is_section_cross(func_node.start_point[0]+1, func_node.end_point[0]+1, start_line, end_line):
                functions.append(func_node)
        return functions

    def query_call_exprs_from_func_node(self, node: Node):
    # get all the call expressions from the function node
        captures = self._run_query_and_get_captures('function_calls', node)
        for call in captures:
            call_node = call[0]
            print(call_node.text)

    @staticmethod
    def is_section_cross(x1, x2, y1, y2):
        return x1 < y1 <= x2 or x1 < y2 <= x2 or y1 < x1 <= y2 or y1 < x2 <= y2

    @staticmethod
    def get_function_signature_from_node(node: Node) -> str:
        """
        Returns the function signature from the node
        """
        function_name = node.child_by_field_name('name').text.decode('utf-8')
        param_types = []
        for ch in node.children:
            if ch.type == 'parameter':
                param_types.append(ch.child_by_field_name('type').text.decode('utf-8'))
        function_signature = f"{function_name}({','.join(param_types)})"
        return function_signature
    
    @staticmethod
    def get_function_paramters_from_node(node: Node) -> List[str]:
        """
        Returns the function parameters from the node
        """
        parameters = []
        for ch in node.children:
            if ch.type == 'parameter':
                parameters.append(ch.text)
        return parameters
     

if __name__ == "__main__":
    parser = SolParser()
    parser.parse_file('./parser/demo.sol')
    conts = parser.get_all_contract_captures()
    for cont in conts:
        print(parser.get_contract_info_from_capture(cont))
        funcs = parser.get_all_function_names_from_capture(cont)
        for func in funcs:
            print(func)
        break


# SOLIDITY_LANGUAGE = Language('parser/build/my-languages.so', 'solidity')

# parser = Parser()
# parser.set_language(SOLIDITY_LANGUAGE)

# def parse_code(code):
#     return parser.parse(bytes(code, "utf8"))

# query = SOLIDITY_LANGUAGE.query(
#     '''
#     (function_definition
#         name: (identifier) @function_name
#     )
#     '''
# )

# with open('parser/demo.sol') as f:
#     code = f.read()
#     tree = parse_code(code)

# captures = query.captures(tree.root_node)

# print(captures)

# def traverse_tree(tree: Tree) -> Generator[Node, None, None]:
#     cursor = tree.walk()

#     visited_children = False
#     while True:
#         if not visited_children:
#             yield cursor.node
#             if not cursor.goto_first_child():
#                 visited_children = True
#         elif cursor.goto_next_sibling():
#             visited_children = False
#         elif not cursor.goto_parent():
#             break


# # get_all_function_names
# def get_all_function_names(tree):
#     function_names = set()
#     for node in traverse_tree(tree):
#         if node.type == 'function_definition':
#             function_names.add(node.child_by_field_name('name').text)
#     return function_names


# # get_all_implemented_functions
# def get_all_implemented_functions(tree):
#     implemented_functions = set()
#     cursor = tree.walk()
#     visited_children = False
#     while True:
#         if not visited_children:

#             if cursor.node.type == 'function_definition' and cursor.node.parent.parent.type == 'contract_declaration':
#                 implemented_functions.add(cursor.node.child_by_field_name('name').text)
                
#             if not cursor.goto_first_child():
#                 visited_children = True

#         elif cursor.goto_next_sibling():
#             visited_children = False
        
#         elif not cursor.goto_parent():
#             break

#     return implemented_functions