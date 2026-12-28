"""Wikimedia primary file pages and original, unmodified web previews inspected during verification."""
from urllib.parse import unquote, quote, urlsplit
def key(url):
    return unquote(urlsplit(url).path.split(':')[-1].split('File%3A')[-1]).replace(' ','_').replace('’',"'").casefold()
def page(title):
    return 'https://commons.wikimedia.org/wiki/File:'+quote(title,safe='_-.,')
def fileitem(title,url,credit,tag,label,note):
    return dict(file=title,url=page(title),img='https://thumb.wikimedia.org/wikipedia/commons/thumb/'+url,credit=credit,tag=tag,label=label,note=note)
cc={'CC BY-SA 4.0':'https://creativecommons.org/licenses/by-sa/4.0/',
    'CC BY 2.0':'https://creativecommons.org/licenses/by/2.0/',
    'CC0 1.0':'https://creativecommons.org/publicdomain/zero/1.0/'}
gallery=[
 fileitem('The_Ultimate_Word_-_Maa.jpg','f/f0/The_Ultimate_Word_-_Maa.jpg/250px-The_Ultimate_Word_-_Maa.jpg','Rupam Dey','CC BY-SA 4.0','Care during work','A mother feeds a child while working. Use for the effort involved in care. Her family structure is unknown.'),
 fileitem('Father&son.jpg','5/5e/Father%26son.jpg/250px-Father%26son.jpg','Mad manu1','CC BY-SA 4.0','A hand on the way','Two figures walk hand in hand, seen from behind. A strong portrait reference for companionship, with faces out of view.'),
 fileitem('Homework_01.jpg','8/80/Homework_01.jpg/330px-Homework_01.jpg','Kwameghana (Bright Kwame Ayisi)','CC0 1.0','Working through homework','A parent leans over an exercise book with a child. A literal fit for “padhai”. A landscape composition that needs care in portrait framing.'),
 fileitem('Father_with_son.jpg','e/e8/Father_with_son.jpg/330px-Father_with_son.jpg','Chetansoni','CC BY-SA 4.0','A quiet embrace','An adult holding a child, looking toward the camera. A posed portrait, less useful for showing a task being shared.'),
 fileitem('Father_and_child,_Dhaka.jpg','3/3b/Father_and_child%2C_Dhaka.jpg/250px-Father_and_child%2C_Dhaka.jpg','Steve Evans','CC BY 2.0','Together in Dhaka','An adult holds a child close. Keep it in a positive context. The image tells us nothing about relationships outside the frame.'),
 fileitem('Daughter_on_father’s_shoulders.jpg','e/ef/Daughter_on_father%E2%80%99s_shoulders.jpg/250px-Daughter_on_father%E2%80%99s_shoulders.jpg','Yash8965','CC BY-SA 4.0','A ride on shoulders','A walk photographed from behind. A clear example of shared time that keeps the child’s face out of view.')]
bykey={key(v['url']):v for v in gallery}

