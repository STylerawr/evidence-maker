class WinPermissions:
    """Windows needs no capture permissions."""

    def status(self):
        return {"screen_recording": True, "accessibility": True}

    def open_settings(self, which):
        pass
