# The slot is chosen by EFI Boot Guard, with the kernel arguments
if [[ "$( </proc/cmdline )" =~ root=PARTLABEL=system-([ab]) ]]; then
  PS1="[\u@\h (${BASH_REMATCH[1]^^}) \W]\\$ "
fi
