"""Screen factories of the UI host. Each screen module is imported when first opened."""


def _settings(host, message):
    from .settings_screen import SettingsScreen

    return SettingsScreen(host, message)


def _new_project(host, message):
    from .new_project import NewProjectScreen

    return NewProjectScreen(host, message)


def _list(host, message):
    from .list_screen import ListScreen

    return ListScreen(host, message)


def _about(host, message):
    from .about import AboutScreen

    return AboutScreen(host, message)


FACTORIES = {"settings": _settings, "new_project": _new_project, "list": _list, "about": _about}
