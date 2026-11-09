#!/bin/sh
"$FACTORY_HOME/bin/celestia" channel post < "$1" | tee "$2"
