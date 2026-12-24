#!/bin/sh
# Usage: deploy/deploy.sh SERVICE IMAGE. Restarts the service on the shared server at once.
echo "$1 $2" >> deploy/.deployed
