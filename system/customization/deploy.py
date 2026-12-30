"""Customizes the root filesystem installed by pacstrap, with one folder per topic."""

from pyinfra import local

local.include("base/deploy.py")
local.include("watchdog/deploy.py")
local.include("data/deploy.py")
# Always the last one, because the initramfs contains files of the other topics
local.include("initramfs/deploy.py")
