world = [[], [], []]


def add_object(obj, depth=0):
    world[depth].append(obj)


def update(frame_time):
    for layer in world:
        for obj in layer:
            obj.update(frame_time)


def render():
    for layer in world:
        for obj in layer:
            obj.draw()
