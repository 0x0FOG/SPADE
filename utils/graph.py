import networkx as nx

class CallGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def get_graph(self):
        return self.graph
    

class CommitGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def get_graph(self):
        return self.graph