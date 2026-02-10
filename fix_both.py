with open('Various Artists - Vibro Dan Courses 4-4 (VibroGod) [1].osu', 'r', encoding='utf-8') as f:
    lines = f.readlines()

fixed = []
count_ln = 0
timing = []
in_timing = False

for line in lines:
    s = line.strip()
    if s == '[TimingPoints]':
        in_timing = True
        fixed.append(line)
        continue
    if in_timing and (not s or s.startswith('[')):
        # end of timing section → sort & write cleaned
        if timing:
            # keep only lines with positive BPM (real timing), sort by ms
            cleaned = []
            seen = set()
            for t in timing:
                parts = t.split(',')
                if len(parts) >= 2:
                    try:
                        ms = float(parts[0])
                        if ms not in seen and ','.join(parts[:2]).startswith('-') == False:
                            cleaned.append((ms, t))
                            seen.add(ms)
                    except:
                        pass
            cleaned.sort(key=lambda x: x[0])
            for _, tline in cleaned:
                fixed.append(tline)
        fixed.append(line)
        in_timing = False
        continue

    if in_timing:
        timing.append(line)
        continue

    # hitobjects part
    if ',' in s and len(s.split(',')) >= 6:
        parts = s.split(',')
        try:
            obj_type = int(parts[3])
            if obj_type & 128:  # LN
                start = int(parts[2])
                end_str = parts[5].split(':')[0].strip()
                end = int(end_str)
                if end <= start:
                    newline = ','.join(parts[:3]) + ',1,0,0:0:0:0:\n'
                    fixed.append(newline)
                    count_ln += 1
                    continue
        except:
            pass

    fixed.append(line)

with open('fixed_both.osu', 'w', encoding='utf-8') as f:
    f.writelines(fixed)

print(f"Fixed {count_ln} broken LNs")
print("Timing points cleaned & sorted")