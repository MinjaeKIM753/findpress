"""What a person (or an AI) would type for each button, going by what is on the screen."""
CASES = {
    "aria-differs": "Start free trial", "aria-other-words": "Send message", "split-text": "Download report",
    "css-upper": "SIGN OUT", "css-content": "Archive", "image-text": "Buy ticket",
    "truncated": "Synchronize everything", "icon-class": "delete", "icon-child-class": "settings",
    "icon-svg-title": "share", "icon-testid": "refresh", "icon-emoji": "notifications", "icon-background": "menu",
    "icon-bare": "search", "plain-div": "Upgrade plan", "delegated": "Mark all as read",
    "pointer-events": "Pin message", "label-checkbox": "Dark mode", "row-a": "Remove Invoice A",
    "row-b": "Remove Invoice B", "canvas": "Rotate canvas", "below-fold": "Delete workspace",
}
# Only a drawing, with nothing said about it anywhere. The MCP server shows these to the AI as pictures.
NEED_EYES = {"icon-background", "icon-bare"}
