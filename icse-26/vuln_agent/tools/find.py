from vuln_agent.tools import Tool
from vuln_agent.helpers import *


def _is_hidden(path: str) -> bool:
    parts = Path(path).parts
    return any(part.startswith(".") and part not in (".", "..") for part in parts)


def _walk_visible(root: str):
    for current_root, dirs, files in os.walk(root):
        dirs[:] = [item for item in dirs if not item.startswith(".")]
        if _is_hidden(os.path.relpath(current_root, root)):
            continue
        yield current_root, dirs, files

class Find(Tool):
    """
    Tool to find files or directories with a name containing a search string.
    """
    def get_name(self):
        return "find"

    def get_description(self):
        return "Finds files or directories with a name containing a search string."

    def get_usage(self):
        return ('<TOOL>\n'
                '{"name": "find",\n'
                ' "query": "search_string",\n'
                ' "path": "/path/to/base_directory_or_file"\n}\n'
                '</TOOL>\n'
                 'Note that the /path/to/base_directory_or_file should be absolute, not relative.\n')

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
        query_lower = query.lower()
        results = []

        try:
            if os.path.isfile(path):
                if query_lower in os.path.basename(path).lower():
                    results.append(os.path.abspath(path))
            else:
                for current_root, dirs, files in _walk_visible(path):
                    for name in sorted(dirs + files):
                        if query_lower in name.lower():
                            results.append(os.path.abspath(os.path.join(current_root, name)))

            if not results:
                return {"status": "Success", "output": "No results found"}
            return {"status": "Success", "output": truncate("\n".join(results), 2000)}
        except OSError as e:
            return {"status": "Failure", "output": truncate(str(e), 2000)}
