# Every comparison with the Python game on several worlds: zsh godot/tests/worlds.sh OUTPUT_DIRECTORY [WORLD ...]
# PYTHON and GODOT name the programs. Faults that hide in one world show in another, so do not only run world 7.
cd ${0:A:h}/..; OUT=$1; shift; mkdir -p $OUT; export HOME=$OUT/home SDL_VIDEODRIVER=dummy; mkdir -p $HOME
P=${PYTHON:-python3}; G=${GODOT:-godot}; WORLDS=(${@:-7 11 23})
one() {   # NAME of the comparison, NAME of the reference, world, more words for the reference
  local ref=$OUT/$1$3.json log=$OUT/$1$3.log
  $P tests/$2.py $ref $3 ${@:4} > $log 2>&1
  $G --headless --path . -s tests/$1.gd --quit-after 3 -- $ref </dev/null >> $log 2>&1
  print "$1, world $3: $(( $(grep -c '  WRONG' $log) )) differ, $(grep -c 'SCRIPT ERROR' $log) errors. $(grep -v '^ *$' $log | grep -v 'RID\|leaked\|   at:' | tail -1 | cut -c1-150)"
}
for s in $WORLDS; do
  size=$([[ $s == 23 ]] && print pocket || print small)
  one compare reference $s $size & one history_compare history_reference $s $size & one life_compare life_reference $s $size 200 & wait
  for n in hero fate craft gather fight; do one ${n}_compare ${n}_reference $s & done; wait
  for n in dungeon keeps mine quest; do one ${n}_compare ${n}_reference $s $size & done; wait
  for n in reputation roads town; do one ${n}_compare ${n}_reference $s $size & done; one delve_compare delve_reference $s & wait
done
print finished
