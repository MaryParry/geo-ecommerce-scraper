$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition
python "$scriptPath\scrape_product.py" $args
