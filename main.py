# Safe start: the servos get no signal, so they stay still at power-up.
# To balance on battery power later, replace this with:
#   import balance
#   balance.run()
print('main.py: motors off. Run balance.run() to start balancing.')
