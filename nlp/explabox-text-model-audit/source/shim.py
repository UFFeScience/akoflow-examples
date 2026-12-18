def patch_text_sensitivity():
    """Runtime fix for text_sensitivity 0.3.6 apply_perturbation: the key-repair loop calls abs() on
    every key although instance keys can be strings, and perturbed items arrive as instance objects
    instead of strings, which sklearn's TfidfVectorizer cannot lower-case."""
    import text_sensitivity.sensitivity as ts
    from instancelib.labels.memory import MemoryLabelProvider
    from instancelib.environment.text import TextEnvironment
    from instancelib.instances.text import TextInstanceProvider
    from text_sensitivity.perturbation.base import Perturbation

    def apply_perturbation(dataset, perturbation):
        if isinstance(dataset, TextEnvironment):
            dataset = dataset.dataset
        if not isinstance(perturbation, Perturbation):
            perturbation = perturbation()
        new_data, attributes = [], []
        for key in dataset:
            for instances, labels in perturbation(dataset[key]):
                new_data.extend(instances) if isinstance(instances, list) else new_data.append(instances)
                attributes.extend(labels) if isinstance(labels, list) else attributes.append(labels)
        objs = [x for x in new_data if hasattr(x, "identifier")]
        ip = TextInstanceProvider.from_data([x for x in new_data if not hasattr(x, "identifier")])
        if objs:
            ip.add_range(*objs)  # keep "<parent>|<n>" identifiers so ground truth can be traced back
        ip.add_range(*dataset.get_all())
        lp = MemoryLabelProvider.from_tuples(attributes)
        ints = [k for k in ip.key_list if isinstance(k, int)]
        if ints:
            most_extreme = max(ints, key=abs)
            if abs(most_extreme) > len(ip):
                inst = ip[most_extreme]; ip.__delitem__(inst.identifier); inst.identifier = 0; ip.add(inst)
        return ip, lp
    ts.apply_perturbation = apply_perturbation
