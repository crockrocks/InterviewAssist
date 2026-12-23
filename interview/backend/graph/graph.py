from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from graph import nodes
from graph.state import ScreeningState


@lru_cache
def get_compiled_graph():
    graph = StateGraph(ScreeningState)
    graph.add_node('retrieve', nodes.retrieve)
    graph.add_node('grade', nodes.grade)
    graph.add_node('rewrite', nodes.rewrite)
    graph.add_node('judge', nodes.judge)
    graph.add_edge(START, 'retrieve')
    graph.add_edge('retrieve', 'grade')
    graph.add_conditional_edges('grade', nodes.after_grade, ['rewrite', 'judge'])
    graph.add_conditional_edges('rewrite', nodes.after_rewrite, ['retrieve', 'judge'])
    graph.add_edge('judge', END)
    return graph.compile()
