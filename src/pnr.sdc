source $::env(FALLBACK_SDC)

# Allow for the slower extracted edges after routing. Signoff uses the original
# SKY130 limits (0.75 ns transition and 10 loads).
set_max_transition 0.65 [current_design]
set_max_fanout 6 [current_design]
