"""The application, with one package for each service and one for what they share.

* `pisugar`, `camera` and `hotspot`: the services which use the hardware
* `controller`: the service which decides what to do with it
* `website` and `command`: they only call the controller
* `common`: how the services talk to each other
"""
