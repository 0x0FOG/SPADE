import toml
import yaml

class ReMappingHandler():
    """
    collect `remappings.txt` content
    """
    def __init__(self):
        self.re_mapping = []

    def handle_remapping_txt(self, path):
        with open(path, 'r') as f:
            lines = f.readlines()
        return self.update_mapping(lines)

    def update_libs(self, libs):
        for lib in libs:
            rm_pair = (lib+'/', '')
            self.re_mapping.append(rm_pair)

    def update_mapping(self, maps):
        # handle mapping
        # e.g.k:ds-test/=v:lib/ds-test/src/
        cur_remapping = {}
        for item in maps:
            item = item.strip()
            if item == '':
                continue
            key, value = item.split('=')
            cur_remapping[value] = key
        return cur_remapping

    def add_remapping_from_dict(self, data, base_root='', cur_root=''):
        for val, k in data.items():
            rm_pair = (val, k)
            self.re_mapping.append(rm_pair)
        if base_root != cur_root:
            sub_root = cur_root[len(base_root):]
            sub_root = sub_root.strip('/')
            if sub_root != '':
                for val, k in data.items():
                    rm_pair = (sub_root + '/' + val, k)
                    self.re_mapping.append(rm_pair)