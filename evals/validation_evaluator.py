"""DayAlign adapter for the existing check_conflicts cases."""
from agent.conversation import Conversation, chat
from evals.tool_calling import Case, inspect_trace


def make_live():
    llm = Conversation().llm

    def evaluate(case):
        intervals = tuple(map(tuple, case.get('intervals', [])))
        expected = Case(case['id'], case['prompt'], intervals, case.get('overlap', False))
        conv = Conversation(llm=llm)
        answer = chat(conv, expected.prompt)
        total, checks, successful, matched = inspect_trace(expected, conv.last_turn)
        if answer.strip() and (matched if intervals else total == 0):
            return []
        return [{'reason': 'unexpected_tool_behavior', 'calls': total,
                 'check_conflicts': checks, 'successful': successful, 'matched': matched}]

    return evaluate
