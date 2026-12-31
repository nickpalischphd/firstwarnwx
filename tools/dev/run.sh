python3 tools/models/upper.py $1; cat $1/log.txt; du -sh $1/upper/*/*; rm -f $1/SKIP
python3 tools/models/polar.py $1; cat $1/log.txt; du -sh $1/polar $1/polar/*; head -c 600 $1/polar/ussnow.json
rm -rf $1/upper/*/250 $1/upper/*/300 $1/upper/*/500
