"""The commands which run the services. On the machine, systemd starts them: see the units in the systemd folder."""

from importlib import import_module

from click import Command

SERVICES = {
    "camera": "takes the pictures",
    "pisugar": "reads the battery, and sets the alarm which starts the machine",
    "wifi-hotspot": "creates a Wi-Fi network",
    "wifi-client": "joins a Wi-Fi network",
    "controller": "decides what the other ones do",
    "website": "shows the pictures, and changes the settings",
}


def create_service_commands() -> list[Command]:
    return [_create_service_command(name, role) for name, role in SERVICES.items()]


def _create_service_command(name: str, role: str) -> Command:
    def run() -> None:
        # Only the one which is run is imported: the machine doesn't have a lot of memory
        import_module(f"radium226.jean_loup.app.{name.replace('-', '_')}.main").main()

    return Command(name, callback=run, help=f"Run the service which {role}.")
