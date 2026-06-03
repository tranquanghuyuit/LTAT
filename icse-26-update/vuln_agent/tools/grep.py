from vuln_agent.tools import Tool
from vuln_agent.helpers import *


MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_MATCHES = 200


def _visible_files(path: str):
    if os.path.isfile(path):
        yield path
        return

    for current_root, dirs, files in os.walk(path):
        dirs[:] = [item for item in dirs if not item.startswith(".")]
        for name in sorted(files):
            if name.startswith("."):
                continue
            yield os.path.join(current_root, name)

class Grep(Tool):
    """
    Tool to search for a string in the contents of a single file or all files in a directory.
    """
    def get_name(self):
        return "grep"

    def get_description(self):
        return "Searches for a string in the contents of a single file or all files in a directory."

    def get_usage(self):
        return ('<TOOL>\n'
                '{"name": "grep",\n'
                ' "query": "search_string",\n'
                ' "path": "/path/to/directory_or_file"\n}\n'
                '</TOOL>\n'
                 'Note that the /path/to/directory_or_file should be absolute, not relative.\n')

    def __init__(self, logger: Logger):
        self.logger = logger

    def execute(self, param_dict: str):
        """
        Executes the tool with the given LLM output.
        """
        query = param_dict.get("query")
        path = param_dict.get("path")
        if not query:
            return {"status": "Failure", "output": "Missing 'query' field"}
        if not path:
            return {"status": "Failure", "output": "Missing 'path' field"}
        # Check if there are other keys in the param_dict
        for key in param_dict.keys():
            if key not in ["name", "query", "path"]:
                return {"status": "Failure", "output": f"Unknown field '{key}'"}
        # Check if the path exists
        if not os.path.exists(path):
            return {"status": "Failure", "output": f"Path {path} does not exist"}
        matches = []
        try:
            for file_path in _visible_files(path):
                try:
                    if os.path.getsize(file_path) > MAX_FILE_SIZE:
                        continue
                    with open(file_path, "r", encoding="utf-8", errors="replace") as handle:
                        for line_number, line_text in enumerate(handle, start=1):
                            if query in line_text:
                                matches.append(f"{os.path.abspath(file_path)}:{line_number}:{line_text.rstrip()}")
                                if len(matches) >= MAX_MATCHES:
                                    output = "\n".join(matches)
                                    output += f"\n...(first {MAX_MATCHES} matches shown)\n"
                                    return {"status": "Success", "output": truncate(output, 2000)}
                except (OSError, UnicodeError):
                    continue

            if not matches:
                return {"status": "Success", "output": "No results found"}
            return {"status": "Success", "output": truncate("\n".join(matches), 2000)}
        except OSError as e:
            return {"status": "Failure", "output": truncate(str(e), 2000)}
