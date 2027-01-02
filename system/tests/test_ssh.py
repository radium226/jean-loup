"""The remote access, from the machine to itself."""

from conftest import StartMachine
from machine import Machine

# With -n, it doesn't read what the test sends to the console after it
SSH = "ssh -n -o StrictHostKeyChecking=no -o BatchMode=yes -o ConnectTimeout=20"


def test_only_the_keys_of_the_settings_can_log_in(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    machine.run("ssh-keygen -q -t ed25519 -N '' -f /root/allowed && ssh-keygen -q -t ed25519 -N '' -f /root/unknown")
    # In place of the settings partition, which is read-only
    machine.run("mount -t tmpfs tmpfs /settings")

    machine.run(f"! {SSH} -i /root/allowed root@localhost true")
    machine.run('echo "{\\"sshKeys\\": [\\"$(cat /root/allowed.pub)\\"]}" >/settings/settings.json')
    assert machine.run(f"{SSH} -i /root/allowed root@localhost cat /etc/hostname 2>/dev/null") == "jean-loup"
    machine.run(f"! {SSH} -i /root/unknown root@localhost true")
    # Only who has really logged in
    events = machine.run("jean-loup list-events | grep -o 'ssh .*'").splitlines()
    assert [event.partition(" (")[0] for event in events] == ["ssh connected", "ssh disconnected"]
    assert "name: root, address: " in events[0]

    # Nobody can try the password of root, which is public
    assert allowed_methods(machine) == "publickey"


def allowed_methods(machine: Machine) -> str:
    return machine.run(
        f"{SSH} -o PubkeyAuthentication=no root@localhost true 2>&1 | sed -n 's/.*denied (\\(.*\\))\\./\\1/p'"
    )
