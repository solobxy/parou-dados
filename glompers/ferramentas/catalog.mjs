// id | source model | name | material | collider (b box, t trunk, u open underneath) | size multiplier | options
// mat: soft wood metal glass plastic human animal stone leaf
const T=`
apple|apple|Apple|soft|b|1.8
banana|banana|Banana|soft|b|1.3
orange|orange|Orange|soft|b|1.9
tomato|tomato|Tomato|soft|b|1.9
donut|donut-with-sprinkles|Donut|soft|b|1.8
can|soda-can|Soda can|metal|b|1.6
crushed|crushed-soda-can|Crushed can|metal|b|1.8
cupcake|cupcake|Cupcake|soft|b|2
burger|cheeseburger|Burger|soft|b|1.7
hotdog|hot-dog|Hot dog|soft|b|1.4
fries|french-fries|Fries|soft|b|1.4
coffee|cup-of-coffee|Coffee cup|glass|b|1.7
mushroom|red-mushroom|Mushroom|soft|b|1.7
lolly|lollipop|Lollipop|plastic|b|1.6
toycar|toy-race-car|Toy car|plastic|b|1.5
toytruck|toy-pickup-truck|Toy truck|plastic|b|1.5
egg|egg|Egg|soft|b|2.3
carrot|carrot|Carrot|soft|b|1.5
coin|gold-coin|Gold coin|metal|b|0.55
bottle|soda-bottle|Soda bottle|glass|b|1.5
milk|milk-carton|Milk carton|soft|b|1.4
ketchup|ketchup-bottle|Ketchup|plastic|b|1.7
pineapple|pineapple|Pineapple|soft|b|1.4
watermelon|watermelon|Watermelon|soft|b|1.4
pumpkin|pumpkin|Pumpkin|soft|b|1.5
pizza|pizza|Pizza|soft|b|1.3
cake|birthday-cake|Birthday cake|soft|b|1.5
pan|frying-pan|Frying pan|metal|b|1.2
pot|cooking-pot|Cooking pot|metal|b|1.2
books|books|Books|soft|b|1.3
succulent|small-potted-plant|Little plant|leaf|b|1.3
pillow|pillow|Pillow|soft|b|1.1
laptop|laptop|Laptop|metal|b|1.2
radio|radio|Radio|plastic|b|1.2
gift|wrapped-gift-box|Gift|soft|b|1.3
giftg|round-gift-box-with-a-bow|Round gift|soft|b|1.3
bucket|bucket|Bucket|metal|b|1.3
pylon|pylon|Pylon|plastic|b|1
lamp|table-lamp|Table lamp|glass|b|1
cat|cat|Cat|animal|b|1.3
pug|pug|Pug|animal|b|1.3
flowerp|purple-flower|Purple tulip|leaf|b|1.2
flowerr|red-flower|Red tulip|leaf|b|1.2
flowery|yellow-flower|Yellow tulip|leaf|b|1.2
skull|skull|Old skull|stone|b|1.4
trophy|trophy|Trophy|metal|b|1.2
backpack|hiking-backpack|Backpack|soft|b|1
cone|construction-cone|Traffic cone|plastic|b|1
box|cardboard-box|Cardboard box|soft|b|1.1
chair|chair|Chair|wood|u|1
stool|bar-stool|Bar stool|wood|u|1
trash|trash-can|Trash can|metal|b|1.1
skateboard|skateboard|Skateboard|wood|b|1.1
suitcase|suitcase|Suitcase|plastic|b|1.2
hydrant|fire-hydrant|Fire hydrant|metal|b|1.1
tv|vintage-tv|Old TV|plastic|b|1
toilet|toilet|Toilet|glass|b|1
wheelie|wheelie-bin|Wheelie bin|plastic|b|1.2
chest|closed-chest|Treasure chest|wood|b|1.1
crate|wooden-crate|Wooden crate|wood|b|1.1
bag|low-poly-trash-bag|Trash bag|soft|b|1.1
speaker|small-speaker|Speaker|plastic|b|1.4
tire|car-wheel|Tyre|plastic|b|1.1
plant|potted-plant|Potted plant|leaf|b|0.9
barrel|wooden-barrel|Barrel|wood|b|1
cart|shopping-cart|Shopping cart|metal|b|1.1
gumball|gumball-machine|Gumball machine|glass|b|1.1
hay|hay-bale|Hay bale|soft|b|1.2
washer|washing-machine|Washing machine|metal|b|1
scooter|kick-scooter|Scooter|metal|b|1
dog|dog|Dog|animal|b|1.1
sheep|sheep|Sheep|animal|b|1.1
pig|pig|Pig|animal|b|1
armchair|armchair|Armchair|soft|b|1.2
sofa|sofa|Sofa|soft|b|1.1
couch|soft-couch|Couch|soft|b|1
bench|park-bench|Park bench|wood|u|1.2
fence|wooden-fence|Fence|wood|b|1.1
bike|bicycle|Bicycle|metal|b|1
arcade|arcade-machine|Arcade machine|plastic|b|1.1
vending|vending-machine|Vending machine|metal|b|1.1
pinball|pinball-machine|Pinball|plastic|b|1.1
claw|claw-machine|Claw machine|glass|b|1.1
airhockey|air-hockey-table|Air hockey|plastic|b|1
fridge|fridge|Fridge|metal|b|1
bath|bathtub|Bathtub|glass|b|1
umbrella|beach-umbrella|Beach umbrella|soft|t|1.1
umbrella2|parasol|Parasol|soft|t|1.1|hue:160>350
table|table|Table|wood|u|1
rtable|round-table|Round table|wood|t|1.1
snowman|snowman-with-a-hat|Snowman|soft|b|1.1
mannequin|mannequin|Mannequin|plastic|b|1
rowboat|small-rowing-boat|Rowing boat|wood|b|1
canoe|canoe|Canoe|wood|b|0.9
dumpster|dumpster|Dumpster|metal|b|1.1
stopsign|stop-sign|Stop sign|metal|t|1
tent|small-camping-tent|Tent|soft|b|1.3
tentb|canvas-tent|Canvas tent|soft|b|1.2
logs|stack-of-logs|Log pile|wood|b|1
rock|large-rock|Rock|stone|b|1
stump|low-poly-tree-stump|Tree stump|wood|b|1.2
bush|bush|Bush|leaf|b|1
fruitstand|fruit-stand|Fruit stand|wood|b|1.1
flowerstand|flower-display|Flower stand|leaf|b|1.1
cow|cow|Cow|animal|b|1
horse|horse|Horse|animal|b|1
stallr|red-market-stall|Red market stall|wood|u|1.25
stallg|green-market-stall|Green market stall|wood|u|1.25
wagon|market-cart|Market cart|wood|b|1.1
minimill|minigolf-windmill|Mini windmill|wood|b|1.3
minicastle|minigolf-castle|Mini castle|stone|b|1.6
traffic|traffic-light|Traffic light|metal|t|1.2
lamppost|modern-street-lamp|Street lamp|metal|t|0.85
fountain|round-fountain|Fountain|stone|b|1.6
garden|small-garden-tree|Small tree|leaf|t|1
treeg|garden-tree|Garden tree|leaf|t|1.1
treer|round-tree|Round tree|leaf|t|1
treeo|oak-tree|Oak tree|leaf|t|1
treep|pine-tree|Pine tree|leaf|t|0.9
palm|palm-tree-with-coconuts|Palm tree|leaf|t|0.95
sedan|sedan|Car|metal|b|1
taxi|taxi|Taxi|metal|b|1
police|police-car|Police car|metal|b|1
hatch|hatchback|Hatchback|metal|b|1.05
wagoncar|family-car|Family car|metal|b|1
compact|compact-car|Compact car|metal|b|1
carp|sedan|Purple car|metal|b|1|hue:20>285
carg|taxi|Green car|metal|b|1|hue:45>150
van|delivery-van|Delivery van|metal|b|1
ambulance|ambulance|Ambulance|metal|b|1
firetruck|fire-truck|Fire truck|metal|b|1
garbage|garbage-truck|Garbage truck|metal|b|1
pickup|truck|Pickup|metal|b|1
monster|monster-truck|Monster truck|metal|b|1.1
bus|city-bus|City bus|metal|b|0.85
schoolbus|school-bus|School bus|metal|b|0.9
container|shipping-container|Container|metal|b|1
containerb|shipping-container|Blue container|metal|b|1|hue:20>215
containerg|shipping-container|Green container|metal|b|1|hue:20>150
yacht|motor-yacht|Yacht|plastic|b|0.9
sailboat|sailboat|Sailboat|wood|b|1
billboard|billboard|Billboard|metal|u|1
eventtent|event-tent|Event tent|soft|u|1
watertower|rooftop-water-tower|Water tank|wood|b|1.3
crane|factory-crane|Crane|metal|t|1.3
housea|bungalow|Bungalow|stone|b|0.95|hue:155>8
houseb|cottage|Cottage|stone|b|1|hue:155>210
housec|family-house|Family house|stone|b|0.95|hue:155>28
housed|house-with-a-gable-roof|House|stone|b|1|hue:155>340
housee|two-story-house|Two-story house|stone|b|1|hue:155>265
housef|suburban-house|Big house|stone|b|1|hue:155>45
shopa|corner-shop-building|Corner shop|stone|b|1|wall:#ffc27a
shopb|corner-building|Flats|stone|b|0.95
shopc|town-house|Town house|stone|b|1.05
shopd|city-apartment-building|Apartments|stone|b|0.95
officea|office-building|Office|stone|b|1|wall:#8fd3ff
officeb|business-building|Bank|stone|b|0.95|wall:#ff9db0
mill|red-windmill|Windmill|wood|b|1
towera|skyscraper|Skyscraper|stone|b|0.36|wall:#b9a5ff
towerb|stepped-skyscraper|Big tower|stone|b|0.215|wall:#7fe0cf
ramp|KIT:mini-skate/ramp|Skate ramp|wood|r|1|sc:5:7.1:9
rampb|KIT:mini-skate/ramp|Big ramp|wood|r|1|sc:6.5:8.6:11,hue:20>200
spring|spring|Jump pad|plastic|n|1.6
qbox|question-mark-box|Power-up|plastic|n|1
cloud|cloud|Cloud|soft|n|1
cloudb|small-cloud|Cloud|soft|n|1
p1|blonde-woman|Lady|human|b|1
p2|construction-worker|Builder|human|b|1
p3|man-in-a-suit|Businessman|human|b|1
p4|man-with-a-beard|Bearded man|human|b|0.95
p5|man-with-glasses|Man with glasses|human|b|1
p6|police-officer|Police officer|human|b|1
p7|scientist|Scientist|human|b|1
p8|woman-with-purple-hair|Cool lady|human|b|1
p9|woman-with-long-hair|Redhead|human|b|1
p10|skater-boy|Skater boy|human|b|1
p11|skater-girl|Skater girl|human|b|1
p12|shop-assistant|Shop assistant|human|b|1
p13|farmer|Farmer|human|b|1
c_dog|cube-dog|Biscuit|animal|n|1
c_cat|cube-cat|Smokey|animal|n|1
c_chick|cube-chick|Pip|animal|n|1
c_pig|cube-pig|Truffle|animal|n|1
c_bunny|cube-bunny|Clover|animal|n|1
c_cow|cube-cow|Moo|animal|n|1
c_monkey|cube-monkey|Coco|animal|n|1
c_parrot|cube-parrot|Rio|animal|n|1
c_eleph|cube-elephant|Peanut|animal|n|1
c_tiger|cube-tiger|Rajah|animal|n|1
c_lion|cube-lion|Goldie|animal|n|1
c_robot|small-robot|Bolt|metal|n|1
c_alien|purple-alien|Zib|human|n|1
c_ghost|ghost|Boo|soft|n|1
c_pirate|old-pirate|Captain Salt|human|n|1
c_knight|knight|Sir Tin|metal|n|1
c_vamp|vampire|Count Roll|human|n|1
c_skel|skeleton|Rattles|stone|n|1
c_astro|alien-in-a-space-suit|Nova|metal|n|1
machine|gumball-machine|Capsule machine|glass|n|1
`.trim().split('\n').map(l=>{const[id,src,name,mat,col,k,opt]=l.split('|');return{id,src,name,mat,col,k:+k,opt}});
export default T;
