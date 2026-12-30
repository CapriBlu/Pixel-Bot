"""Excerpt from Aider, Apache-2.0. Upstream commit 5dc9490bb35f9729ef2c95d00a19ccd30c26339c. See docs/licenses/Aider-LICENSE.txt. Extracted without substantive changes."""

def perfect_replace(whole_lines, part_lines, replace_lines):
    part_tup = tuple(part_lines)
    part_len = len(part_lines)

    for i in range(len(whole_lines) - part_len + 1):
        whole_tup = tuple(whole_lines[i : i + part_len])
        if part_tup == whole_tup:
            res = whole_lines[:i] + replace_lines + whole_lines[i + part_len :]
            return "".join(res)
