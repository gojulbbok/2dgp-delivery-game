world = [[], [], []]


def add_object(obj, depth=0):
    world[depth].append(obj)


def update(frame_time):
    for layer in world:
        for obj in layer:
            obj.update(frame_time)


def render(foreground=None):
    for layer in world:
        for obj in layer:
            if obj is not foreground:
                obj.draw()
    if foreground is not None:
        foreground.draw()
