#include "lvgl.h"
#include "esp_heap_caps.h"
#include <string.h>
#include <strings.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "esp_rom_crc.h"

typedef struct {
    int16_t x, y, w, h, size, align, to, qr;
    uint32_t color;
    const char *label;
} node_t;
#include "layout.inc"

extern const uint8_t home_data[] asm("_binary_home_bin_start");
extern const uint8_t inner_data[] asm("_binary_inner_bin_start");
static lv_image_dsc_t scene[2], code;
static uint16_t pixels[246 * 246];
static int recent = 3;
static lv_obj_t *background;

static const lv_font_t *font(int size) {
    switch (size) {
        case 16: return &lv_font_montserrat_16;
        case 20: return &lv_font_montserrat_20;
        case 24: return &lv_font_montserrat_24;
        case 32: return &lv_font_montserrat_32;
        default: return &lv_font_montserrat_18;
    }
}

static lv_image_dsc_t rgb565(const void *data, unsigned w, unsigned h) {
    return (lv_image_dsc_t){
        .header = {.magic = LV_IMAGE_HEADER_MAGIC, .cf = LV_COLOR_FORMAT_RGB565,
                   .w = w, .h = h, .stride = w * 2},
        .data = data, .data_size = w * h * 2
    };
}

static void draw_qr(int index) {
    const char *bits = index < 0 ? "111111101010111110111101101111111100000100101011100100110001000001101110100011010010011101001011101101110100000011000110011101011101101110101101000111001101001011101100000101101010011010100101000001111111101010101010101010101111111000000000101110010011101100000000011111110111010011110010100110001100000000110110111101101010000111101100111001011111000110000011010001001000011010101100110000011110001110101000010100001011010111000010101011111101001100011001100001101101100001011001101010000101110111101000101001011000111011001110110010100011101010000011100100000011000001000100000110101001001101011001110100000101100000011110110110101001010001010111100011011100110100100101110000110000110010000110011011010111010001001011001000100111100010011100110010100111110101000010111001011111100100011100101000110101110000010010111110001000000001011011110110000100010011111111101111100101101011101011110100000101111001110000101100011100101110101111110001110100111110000101110101101010010100000110111101101110101110100110100111101001100100000101010000001000100000011100111111100000001110101010101010010" : qr_bits[index];
    int side = strlen(bits) == 33 * 33 ? 33 : 37;
    int scale = 246 / (side + 8);
    int margin = (246 - scale * side) / 2;
    memset(pixels, 255, sizeof(pixels));
    for (int y = 0; y < side; ++y) {
        for (int x = 0; x < side; ++x) {
            if (bits[y * side + x] != '1') continue;
            for (int j = 0; j < scale; ++j)
                memset(&pixels[(margin + y * scale + j) * 246 + margin + x * scale],
                       0, scale * sizeof(uint16_t));
        }
    }
    code = rgb565(pixels, 246, 246);
}

static void render(int id);
static void map_screen(void);
static char map_event[17], map_status[12], map_label[100];
static char map_place[101];
static lv_obj_t *map_input;
static bool map_visible;
static void edit_destination(void);
static void submit_destination(void);
static void live_screen(int id);
static bool has_live_menu;
static void brief_screen(int page);
static char review_event[17];
static bool show_ingredients;
static int recipe_scroll[2];
static char recipe_event[17];
static lv_obj_t *recipe_body;
static bool publishing;
static bool publish_result;
static lv_timer_t *publish_timer;
void menu_frame(char *line);

static void publish_timeout(lv_timer_t *timer) {
    (void)timer;
    publish_timer=NULL;
    char error[]="DECISION_ERROR";
    menu_frame(error);
}

static void navigate(lv_event_t *event) {
    int id = (int)(intptr_t)lv_event_get_user_data(event);
    if (id==221) { edit_destination(); return; }
    if (id==222) { render(93); return; }
    if (id==223) { submit_destination(); return; }
    if (id==224) {
        if (map_input) lv_textarea_set_text(map_input,"");
        return;
    }
    if (id >= 205 && id <= 219) {
        printf("SPOT_ACTION %s %d\n",map_event,id);
        fflush(stdout);
        return;
    }
    if (id == 204) {
        printf("MAP_GO %s\n",map_event);
        fflush(stdout);
        return;
    }
    if ((id == 203 || id == 220) && recipe_body) {
        if (show_ingredients == (id == 203)) return;
        recipe_scroll[show_ingredients] = lv_obj_get_scroll_y(recipe_body);
        show_ingredients = id == 203;
        render(1);
        return;
    }
    if (id == 201 || id == 202) {
        if (!review_event[0]) return;
        printf("DECIDE %s %s\n",review_event,id==201?"approve":"discard");
        fflush(stdout);
        review_event[0]=0;
        publishing=id==201;
        render(publishing ? 92 : 0);
        return;
    }
    if (id == 3) id = recent;
    if (id == 4 && has_live_menu) id = 100;
    if (id >= 50 && id < 70) recent = id + 20;
    if (id == 90) { recent = 90; id = 0; }
    render(id);
}

static void render(int id) {
    map_visible=id==93;
    map_input=NULL;
    recipe_body=NULL;
    if (publish_timer) {
        lv_timer_delete(publish_timer);
        publish_timer=NULL;
    }
    if (id!=92) publishing=false;
    lv_obj_t *screen = lv_screen_active();
    // Create a fresh layer so the active touch target survives its callback.
    lv_obj_t *old = background;
    background = lv_image_create(screen);
    lv_image_set_src(background, &scene[id != 0]);
    lv_obj_remove_flag(background, LV_OBJ_FLAG_SCROLLABLE);
    if (old) {
        lv_obj_add_flag(old, LV_OBJ_FLAG_HIDDEN);
        lv_obj_delete_async(old);
    }
    if (id == 93) {
        map_screen();
        return;
    }
    if (id == 1 || id == 91 || id == 92) {
        brief_screen(id);
        return;
    }
    if (id >= 100) {
        live_screen(id);
        return;
    }
    for (unsigned i = 0; i < pages[id].count; ++i) {
        const node_t *n = &nodes[pages[id].start + i];
        lv_obj_t *obj;
        if (n->qr >= 0) {
            draw_qr(n->qr);
            obj = lv_image_create(background);
            lv_image_set_src(obj, &code);
        } else if (n->size) {
            obj = lv_label_create(background);
            lv_label_set_text_static(obj, n->label);
            lv_obj_set_style_text_color(obj, lv_color_hex(n->color), 0);
            lv_obj_set_style_text_font(obj, font(n->size), 0);
            lv_obj_set_style_text_align(obj, n->align == 2 ? LV_TEXT_ALIGN_RIGHT :
                n->align ? LV_TEXT_ALIGN_CENTER : LV_TEXT_ALIGN_LEFT, 0);
            lv_obj_remove_flag(obj, LV_OBJ_FLAG_CLICKABLE);
        } else {
            obj = lv_obj_create(background);
            lv_obj_remove_style_all(obj);
            lv_obj_remove_flag(obj, LV_OBJ_FLAG_SCROLLABLE);
            lv_obj_set_style_radius(obj, 16, 0);
            lv_obj_set_style_bg_color(obj, lv_color_hex(n->color), 0);
            lv_obj_set_style_bg_opa(obj, n->color ? LV_OPA_COVER : LV_OPA_TRANSP, 0);
            if (n->to >= 0) {
                lv_obj_add_flag(obj, LV_OBJ_FLAG_CLICKABLE);
                lv_obj_set_style_bg_color(obj, lv_color_hex(0xd69058), LV_STATE_PRESSED);
                lv_obj_set_style_bg_opa(obj, LV_OPA_50, LV_STATE_PRESSED);
                lv_obj_add_event_cb(obj, navigate, LV_EVENT_CLICKED, (void *)(intptr_t)n->to);
            }
        }
        lv_obj_set_size(obj, n->w, n->h);
        lv_obj_set_pos(obj, n->x, n->y);
    }
}

void actionos_start(void) {
    lv_obj_remove_flag(lv_screen_active(), LV_OBJ_FLAG_SCROLLABLE);
    scene[0] = rgb565(home_data, 1024, 600);
    scene[1] = rgb565(inner_data, 1024, 600);
    render(0);
}

// Called with the BSP display lock held. Voice can only open a landing page.
void actionos_open(int page) {
    switch (page) {
        case 3: render(recent); break;
        case 0: case 1: case 2: case 4:
        case 91: case 92: case 93: case 94:
            render(page);
            break;
    }
}

typedef struct {
    int paise;
    char dish[55], store[45], eta[21];
} offer_t;
static offer_t offers[20], incoming[20];
static int count, expected = -1, received, scroll_offset;
static char status[20], incoming_status[20];

static lv_obj_t *block(lv_obj_t *parent,int x,int y,int w,int h,int target) {
    lv_obj_t *box = lv_obj_create(parent);
    lv_obj_remove_style_all(box);
    lv_obj_set_pos(box,x,y);
    lv_obj_set_size(box,w,h);
    lv_obj_remove_flag(box,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_radius(box,16,0);
    lv_obj_set_style_bg_color(box,lv_color_hex(0x392636),0);
    lv_obj_set_style_bg_opa(box,LV_OPA_COVER,0);
    if (target >= 0) {
        lv_obj_add_flag(box,LV_OBJ_FLAG_CLICKABLE);
        lv_obj_set_style_bg_color(box,lv_color_hex(0x714439),LV_STATE_PRESSED);
        lv_obj_add_event_cb(box,navigate,LV_EVENT_CLICKED,(void *)(intptr_t)target);
    }
    return box;
}

static int caption(lv_obj_t *parent,int x,int y,int w,int size,const char *text,bool gold) {
    lv_obj_t *label=lv_label_create(parent);
    lv_obj_remove_flag(label,LV_OBJ_FLAG_CLICKABLE);
    lv_label_set_text(label,text);
    lv_obj_set_pos(label,x,y);
    lv_obj_set_style_text_line_space(label,3,0);
    lv_point_t measured;
    lv_text_get_size(&measured,text,font(size),0,3,w,LV_TEXT_FLAG_NONE);
    lv_obj_set_size(label,w,measured.y);
    lv_obj_set_style_text_font(label,font(size),0);
    lv_obj_set_style_text_color(label,lv_color_hex(gold ? 0xffca7c : 0xfff1d9),0);
    return measured.y;
}

static void centered_label(lv_obj_t *parent,int size,const char *text) {
    lv_obj_t *label=lv_label_create(parent);
    lv_obj_remove_flag(label,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_text_font(label,font(size),0);
    lv_obj_set_style_text_color(label,lv_color_hex(0xffca7c),0);
    lv_label_set_text(label,text);
    lv_obj_center(label);
}

static void live_button(int x,int w,const char *name,int target) {
    lv_obj_t *button=block(background,x,502,w,56,target);
    centered_label(button,18,name);
}

static void home_button(void) {
    lv_obj_t *button=block(background,48,500,156,60,0);
    centered_label(button,18,"Home");
}

static char brief[1501], staged[1501], staged_event[17];
static int brief_page, staged_page, staged_draft;
static unsigned long staged_crc;
static size_t staged_size;

// Split only recognizable leading measurements. Keep free-form entries intact.
static char *ingredient_name(char *line) {
    if (line[0]<'0' || line[0]>'9') return line;
    char *split=line+strspn(line,"0123456789./- ");
    if (split[-1]!=' ' || !*split) return line;
    static const char *units[]={"cup","cups","tsp","tbsp","g","kg","ml","l","oz",
        "teaspoon","teaspoons","tablespoon","tablespoons","grams","cloves","pinch",NULL};
    for (int i=0;units[i];i++) {
        size_t n=strlen(units[i]);
        if (!strncasecmp(split,units[i],n) && split[n]==' ' && split[n+1]) {
            split+=n+1;
            break;
        }
    }
    split[-1]=0;
    return split;
}

static void recipe_tab(int x, const char *title, int id, bool active) {
    lv_obj_t *tab=block(background,x,500,198,60,id);
    centered_label(tab,20,title);
    if (active) {
        lv_obj_set_style_bg_color(tab,lv_color_hex(0xffca7c),0);
        lv_obj_set_style_text_color(lv_obj_get_child(tab,0),lv_color_hex(0x291925),0);
    }
}

static void chef_hat(void) {
    // Match the browser header using LVGL primitives, independent of emoji fonts.
    static const uint8_t shapes[][5] = {
        {3,9,20,20,10}, {25,9,20,20,10}, {12,2,24,24,12}, {10,17,28,28,4},
        {10,35,28,3,0}, {18,24,3,8,2}, {28,24,3,8,2}
    };
    for (int i=0; i<7; ++i) {
        const uint8_t *s=shapes[i];
        lv_obj_t *part=block(background,928+s[0],98+s[1],s[2],s[3],-1);
        lv_obj_set_style_radius(part,s[4],0);
        if (i<4) lv_obj_set_style_bg_color(part,lv_color_hex(0xffca7c),0);
        lv_obj_remove_flag(part,LV_OBJ_FLAG_CLICKABLE);
    }
}

static bool recipe_screen(void) {
    // Parse a copy so switching tabs never changes the received recipe.
    static char copy[sizeof(brief)];
    strcpy(copy,brief);
    const char *ing="\n\nINGREDIENTS\n", *method="\n\nMETHOD\n";
    char *items=strstr(copy,ing);
    char *steps=items?strstr(items,method):NULL;
    char *meta=strchr(copy,'\n');
    if (!steps || !meta || meta>=items) return false;
    *meta++=0;
    *items=0;
    *steps=0;
    items+=strlen(ing);
    steps+=strlen(method);
    char *lines=show_ingredients?items:steps;
    int count=1;
    for (char *p=lines;*p;p++) if (*p=='\n') count++;

    lv_obj_t *title=lv_label_create(background);
    lv_obj_set_pos(title,48,101);
    lv_obj_set_width(title,408);
    lv_label_set_long_mode(title,LV_LABEL_LONG_MODE_DOTS);
    lv_obj_set_style_text_font(title,font(32),0);
    lv_obj_set_style_text_color(title,lv_color_hex(0xffca7c),0);
    lv_label_set_text(title,copy);
    char total[32];
    snprintf(total,sizeof(total),"%d %s",count,show_ingredients?"ingredients":"steps");
    centered_label(block(background,470,98,260,46,-1),18,meta);
    centered_label(block(background,744,98,170,46,-1),18,total);

    recipe_body=block(background,48,164,928,312,-1);
    lv_obj_set_style_bg_opa(recipe_body,LV_OPA_TRANSP,0);
    lv_obj_add_flag(recipe_body,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_scroll_dir(recipe_body,LV_DIR_VER);
    lv_obj_set_scrollbar_mode(recipe_body,LV_SCROLLBAR_MODE_AUTO);
    lv_obj_set_style_bg_color(recipe_body,lv_color_hex(0xffca7c),LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_opa(recipe_body,LV_OPA_COVER,LV_PART_SCROLLBAR);
    lv_obj_set_style_width(recipe_body,5,LV_PART_SCROLLBAR);
    int y=0, row_height=0, index=0;
    char *save=NULL;
    for (char *line=strtok_r(lines,"\n",&save);line;line=strtok_r(NULL,"\n",&save)) {
        int col=show_ingredients?index%2:0;
        int width=show_ingredients?450:914;
        lv_obj_t *card=block(recipe_body,col*464,y,width,68,-1);
        lv_obj_remove_flag(card,LV_OBJ_FLAG_CLICKABLE);
        int height;
        if (show_ingredients) {
            if (!strncmp(line,"- ",2)) line+=2;
            char *name=ingredient_name(line);
            height=caption(card,20,14,width-40,20,name,false)+28;
            if (name!=line) height+=caption(card,20,height-8,width-40,18,line,true)+6;
        } else {
            size_t prefix=strspn(line,"0123456789");
            if (prefix && !strncmp(line+prefix,". ",2)) line+=prefix+2;
            char number[12];
            snprintf(number,sizeof(number),"%d",index+1);
            lv_obj_t *badge=block(card,16,14,40,40,-1);
            lv_obj_set_style_radius(badge,LV_RADIUS_CIRCLE,0);
            lv_obj_set_style_bg_color(badge,lv_color_hex(0x694038),0);
            centered_label(badge,18,number);
            height=caption(card,74,20,width-98,20,line,false)+40;
        }
        if (height<68) height=68;
        lv_obj_set_height(card,height);
        if (height>row_height) row_height=height;
        if (!show_ingredients || col) {
            if (col) {
                lv_obj_set_height(lv_obj_get_child(recipe_body,index-1),row_height);
                lv_obj_set_height(card,row_height);
            }
            y+=row_height+12;
            row_height=0;
        }
        index++;
    }
    lv_obj_update_layout(recipe_body);
    lv_obj_scroll_to_y(recipe_body,recipe_scroll[show_ingredients],LV_ANIM_OFF);
    home_button();
    recipe_tab(564,"Ingredients",203,show_ingredients);
    recipe_tab(778,"Steps",220,!show_ingredients);
    return true;
}

static void brief_screen(int page) {
    if (page==1) chef_hat();
    if (page==1 && brief_page==1 && recipe_screen()) return;
    if (publishing) {
        caption(background,48,106,924,32,"LinkedIn",false);
        lv_obj_t *body=block(background,48,172,928,302,-1);
        lv_obj_t *spinner=lv_spinner_create(body);
        lv_obj_set_size(spinner,72,72);
        lv_obj_align(spinner,LV_ALIGN_CENTER,0,-34);
        lv_obj_set_style_arc_color(spinner,lv_color_hex(0xffca7c),LV_PART_INDICATOR);
        lv_obj_set_style_arc_color(spinner,lv_color_hex(0x714439),LV_PART_MAIN);
        centered_label(body,24,"Publishing to LinkedIn...");
        lv_obj_align(lv_obj_get_child(body,-1),LV_ALIGN_CENTER,0,48);
        publish_timer=lv_timer_create(publish_timeout,45000,NULL);
        lv_timer_set_repeat_count(publish_timer,1);
        return;
    }
    bool draft = page==92 && brief_page==92 && review_event[0];
    caption(background,48,106,924,32,page==1?"Kitchen":page==91?"Live news":
            draft?"Review LinkedIn post / Public":"LinkedIn",false);
    lv_obj_t *body=block(background,48,172,928,302,-1);
    if (page==92 && brief_page==92 && publish_result) {
        centered_label(body,24,brief);
        lv_obj_t *result=lv_obj_get_child(body,-1);
        lv_obj_set_width(result,860);
        lv_obj_set_style_text_align(result,LV_TEXT_ALIGN_CENTER,0);
        lv_obj_center(result);
        home_button();
        return;
    }
    lv_obj_add_flag(body,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_scroll_dir(body,LV_DIR_VER);
    lv_obj_set_scrollbar_mode(body,LV_SCROLLBAR_MODE_ON);
    lv_obj_set_style_bg_color(body,lv_color_hex(0xffca7c),LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_opa(body,LV_OPA_COVER,LV_PART_SCROLLBAR);
    lv_obj_set_style_width(body,5,LV_PART_SCROLLBAR);
    const char *content = brief_page==page?brief:
            page==1?"Ask Aparna how to cook your favourite dish.":page==91?"Ask for news about a topic.":"Say create a LinkedIn post about your topic.";
    int content_height=caption(body,20,16,878,20,content,false);
    lv_obj_set_style_pad_bottom(body,16,0);
    if (content_height < 270) lv_obj_set_scrollbar_mode(body,LV_SCROLLBAR_MODE_OFF);
    if (draft) {
        live_button(48,160,"Discard",202);
        live_button(696,280,"Approve & publish",201);
    } else home_button();
}

static void remember_scroll(lv_event_t *event) {
    scroll_offset=lv_obj_get_scroll_y(lv_event_get_target_obj(event));
}

static void live_screen(int id) {
    char text[160];
    if (id == 100) {
        caption(background,48,100,600,32,"Zomato",false);
        caption(background,590,110,390,16,"LIVE SEARCH   /   DEMO CHECKOUT",true);
        home_button();
        if (!count) {
            const char *msg = !strcmp(status,"loading") ? "Finding nearby dishes..." :
                !strcmp(status,"start") ? "Which dish would you like to find?" :
                !strcmp(status,"token") ? "Add your Zomato token in Connect." :
                !strcmp(status,"empty") ? "No priced dishes found. Try another dish." :
                "Search unavailable. Please try again.";
              lv_obj_t *notice=lv_obj_create(background);
              lv_obj_remove_style_all(notice);
              lv_obj_remove_flag(notice,LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_SCROLLABLE);
              lv_obj_set_size(notice,928,80);
              lv_obj_set_pos(notice,48,216);
              centered_label(notice,24,msg);
            return;
        }
        lv_obj_t *list=block(background,48,156,928,326,-1);
        lv_obj_set_style_bg_opa(list,LV_OPA_TRANSP,0);
        lv_obj_add_flag(list,LV_OBJ_FLAG_SCROLLABLE);
        lv_obj_set_scroll_dir(list,LV_DIR_VER);
        lv_obj_set_scrollbar_mode(list,LV_SCROLLBAR_MODE_ON);
        lv_obj_set_style_bg_color(list,lv_color_hex(0xffca7c),LV_PART_SCROLLBAR);
        lv_obj_set_style_bg_opa(list,LV_OPA_COVER,LV_PART_SCROLLBAR);
        lv_obj_set_style_width(list,5,LV_PART_SCROLLBAR);
        int top=0;
        for (int i=0; i<count; i++) {
            const offer_t *item=&offers[i];
            lv_obj_t *row=block(list,0,top,910,96,110+i);
            int title_h=caption(row,24,16,670,20,item->dish,false);
            snprintf(text,sizeof(text),"%s  /  %s",item->store,item->eta);
            int info_h=caption(row,24,26+title_h,858,16,text,false);
            snprintf(text,sizeof(text),"Rs. %d.%02d",item->paise/100,item->paise%100);
            caption(row,712,16,180,20,text,true);
            lv_obj_set_style_text_align(lv_obj_get_child(row,-1),LV_TEXT_ALIGN_RIGHT,0);
            int height=title_h+info_h+44;
            lv_obj_set_height(row,height);
            top+=height+12;
        }
        snprintf(text,sizeof(text),"%d results   /   Swipe to browse",count);
        caption(background,610,518,360,18,text,true);
        lv_obj_update_layout(list);
        lv_obj_scroll_to_y(list,scroll_offset,LV_ANIM_OFF);
        lv_obj_add_event_cb(list,remember_scroll,LV_EVENT_SCROLL_END,NULL);
        return;
    }
    int index=(id-110)%20;
    if (index<0 || index>=count) return;
    const offer_t *item=&offers[index];
    bool qr=id>=130 && id<150, done=id>=150;
    caption(background,48,98,900,32,done?"Simulation complete":qr?"Non-payable demo QR":"Review your meal",false);
    int y=166;
    y+=caption(background,48,y,590,20,item->dish,true)+12;
    y+=caption(background,48,y,590,18,item->store,false)+24;
    snprintf(text,sizeof(text),"Price Rs. %d.%02d   /   Demo delivery Rs. 30",item->paise/100,item->paise%100);
    y+=caption(background,48,y,605,18,text,false)+22;
    snprintf(text,sizeof(text),"Demo total   Rs. %d.%02d",item->paise/100+30,item->paise%100);
    y+=caption(background,48,y,570,24,text,true)+20;
    caption(background,48,y,610,18,"No payment or order will be sent.",false);
    if (qr) {
        draw_qr(-1);
        lv_obj_t *image=lv_image_create(background);
        lv_image_set_src(image,&code);
        lv_obj_set_pos(image,692,178);
    }
    live_button(48,164,done?"Done":"Cancel",0);
    live_button(230,222,"Back to menu",100);
    if (!done) live_button(686,290,qr?"Simulate payment":"Show demo QR",id+20);
}

// Stage complete batches so dropped USB lines cannot mix dishes and prices.
#define MAP_BYTES (512 * 260 * 2)
static uint8_t *map_pixels;
static size_t map_used;
static lv_image_dsc_t map_image;

static char spot_names[5][72], spot_ratings[5][16], spot_message[96];
static int spot_first, spot_count, spot_total, spot_received;
static bool spots_open;

static void spots_screen(void) {
    caption(background,48,90,700,32,"Favourite Places",true);
    caption(background,810,100,190,18,"Google Maps",false);
    if (!spot_count) caption(background,48,230,910,20,spot_message,false);
    for (int i=0;i<spot_count;i++) {
        lv_obj_t *row=block(background,48,148+i*68,928,58,210+spot_first+i);
        lv_obj_t *name=lv_label_create(row);
        lv_obj_remove_flag(name,LV_OBJ_FLAG_CLICKABLE);
        lv_obj_set_width(name,730);
        lv_label_set_long_mode(name,LV_LABEL_LONG_MODE_DOTS);
        lv_obj_set_style_text_font(name,font(20),0);
        lv_obj_set_style_text_color(name,lv_color_hex(0xfff1d9),0);
        lv_label_set_text(name,spot_names[i]);
        lv_obj_align(name,LV_ALIGN_LEFT_MID,20,0);
        caption(row,770,16,150,20,spot_ratings[i],true);
    }
    home_button();
    live_button(226,220,"Back to Map",206);
    if (spot_total>5) live_button(736,240,spot_first?"Previous":"More Places",207);
}

static void submit_destination(void) {
    if (!map_input) return;
    const char *text=lv_textarea_get_text(map_input);
    while (*text==' ') text++;
    if (!*text) {
        lv_textarea_set_text(map_input,"");
        lv_textarea_set_placeholder_text(map_input,"Enter a destination first");
        return;
    }
    if (!strcmp(text,map_place) && !strcmp(map_status,"confirm"))
        printf("MAP_GO %s\n",map_event);
    else
        printf("MAP_TYPED %s\n",text);
    fflush(stdout);
    render(93);
}

static void keyboard_action(lv_event_t *event) {
    if (!map_input) return;
    if (lv_event_get_code(event)==LV_EVENT_CANCEL) render(93);
    else submit_destination();
}

static void edit_destination(void) {
    if (map_input) return;
    lv_obj_t *cover=block(background,0,0,1024,600,-1);
    lv_obj_set_style_radius(cover,0,0);
    lv_obj_set_style_bg_color(cover,lv_color_hex(0x190f20),0);
    caption(cover,32,30,420,32,"Edit destination",true);
    centered_label(block(cover,586,18,124,58,224),20,"Clear");
    centered_label(block(cover,722,18,132,58,222),20,"Cancel");
    centered_label(block(cover,866,18,126,58,223),20,"Go");
    map_input=lv_textarea_create(cover);
    lv_textarea_set_one_line(map_input,true);
    lv_textarea_set_max_length(map_input,100);
    lv_textarea_set_accepted_chars(map_input,"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ,.-'&/()#:+");
    lv_obj_set_style_text_font(map_input,font(24),0);
    lv_obj_set_style_text_color(map_input,lv_color_hex(0xfff1d9),0);
    lv_obj_set_style_bg_color(map_input,lv_color_hex(0x392636),0);
    lv_obj_set_style_border_color(map_input,lv_color_hex(0xffca7c),0);
    lv_obj_set_pos(map_input,32,96);
    lv_obj_set_size(map_input,960,70);
    lv_textarea_set_placeholder_text(map_input,"Place, street or landmark");
    lv_textarea_set_text(map_input,map_place);
    lv_obj_add_state(map_input,LV_STATE_FOCUSED);
    lv_obj_t *keyboard=lv_keyboard_create(cover);
    lv_obj_set_size(keyboard,1024,410);
    lv_obj_align(keyboard,LV_ALIGN_BOTTOM_MID,0,0);
    lv_obj_set_style_bg_color(keyboard,lv_color_hex(0x190f20),0);
    lv_obj_set_style_bg_color(keyboard,lv_color_hex(0x503346),LV_PART_ITEMS);
    lv_obj_set_style_text_color(keyboard,lv_color_hex(0xfff1d9),LV_PART_ITEMS);
    lv_obj_set_style_text_font(keyboard,font(24),LV_PART_ITEMS);
    lv_keyboard_set_textarea(keyboard,map_input);
    lv_obj_add_event_cb(keyboard,keyboard_action,LV_EVENT_READY,NULL);
    lv_obj_add_event_cb(keyboard,keyboard_action,LV_EVENT_CANCEL,NULL);
}

static void map_screen(void) {
    if (spots_open) {
        spots_screen();
        return;
    }
    bool confirm = !strcmp(map_status,"confirm");
    bool ready = !strcmp(map_status,"ready");
    if (!strcmp(map_status,"loading")) {
        lv_obj_t *spinner=lv_spinner_create(background);
        lv_obj_set_size(spinner,76,76);
        lv_obj_align(spinner,LV_ALIGN_CENTER,0,-96);
        lv_obj_set_style_arc_color(spinner,lv_color_hex(0xffca7c),LV_PART_INDICATOR);
        lv_obj_set_style_arc_color(spinner,lv_color_hex(0x714439),LV_PART_MAIN);
        centered_label(background,32,"Loading map...");
        lv_obj_align(lv_obj_get_child(background,-1),LV_ALIGN_CENTER,0,-12);
        caption(background,62,332,900,20,map_place[0]?map_place:"Starting point",false);
        lv_obj_set_style_text_align(lv_obj_get_child(background,-1),LV_TEXT_ALIGN_CENTER,0);
        home_button();
        return;
    }
    const char *label = map_label;
    if (!label[0]) label = confirm ? "Show starting point" : "Say: Navigate to Madurai Junction";
    if (ready) {
        lv_obj_t *img = lv_image_create(background);
        lv_image_set_src(img,&map_image);
        lv_image_set_pivot(img,0,0);
        lv_image_set_scale(img,512);
        lv_obj_set_pos(img,0,0);
    } else {
        caption(background,68,248,900,32,"Maps",true);
        const char *hint=confirm?"Check the destination and tap Go.":
            !strcmp(map_status,"error")?"Tap Edit to try a different destination.":
            "Say a destination or tap Edit to type it.";
        caption(background,68,308,900,20,hint,false);
    }
    // The doubled 512 x 260 map ends at y=520. Keep controls below it.
    lv_obj_t *bar=block(background,0,520,1024,80,-1);
    lv_obj_set_style_radius(bar,0,0);
    lv_obj_set_style_bg_color(bar,lv_color_hex(0x190f20),0);
    centered_label(block(background,16,532,144,56,0),18,"Home");
    lv_obj_t *summary=lv_label_create(bar);
    lv_obj_set_width(summary,ready ? 426 : (confirm ? 530 : 680));
    lv_label_set_long_mode(summary,LV_LABEL_LONG_MODE_DOTS);
    lv_obj_set_style_text_font(summary,font(20),0);
    lv_obj_set_style_text_color(summary,lv_color_hex(0xffca7c),0);
    lv_label_set_text(summary,label);
    lv_obj_align(summary,LV_ALIGN_LEFT_MID,184,0);
    centered_label(block(background,ready?624:(confirm?728:880),532,122,56,221),20,"Edit");
    if (confirm) centered_label(block(background,864,532,144,56,204),20,"Go");
    if (ready) centered_label(block(background,760,532,248,56,205),18,"Favourite Places");
}

static int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c-'0';
    return c >= 'a' && c <= 'f' ? c-'a'+10 : -1;
}

void menu_frame(char *line) {
    if (!strncmp(line,"MAP_NAME ",9)) {
        if (strlen(line+9)<sizeof(map_place)) strcpy(map_place,line+9);
        return;
    }
    if (!strncmp(line,"SPOTS ",6)) {
        char event[17], message[96]="";
        int first,count_rows,total;
        if (sscanf(line+6,"%16[0-9a-f] %2d %2d %2d %95[^\n]",event,&first,&count_rows,&total,message)<4 ||
            strcmp(event,map_event) || strcmp(map_status,"ready") || (first!=0 && first!=5) ||
            total<0 || total>10 || count_rows<0 || count_rows>5 || first+count_rows>total) return;
        spot_first=first;
        spot_count=count_rows;
        spot_total=total;
        spot_received=0;
        strcpy(spot_message,message);
        return;
    }
    if (!strncmp(line,"SPOT_ROW ",9)) {
        if (spot_received<spot_count && sscanf(line+9,"%15[^|]|%71[^\n]",
                spot_ratings[spot_received],spot_names[spot_received])==2) spot_received++;
        return;
    }
    if (!strncmp(line,"SPOT_VIEW ",10) || !strncmp(line,"SPOT_BACK ",10)) {
        if (strcmp(line+10,map_event) || strcmp(map_status,"ready")) return;
        spots_open=line[5]=='V';
        if (spots_open && spot_received!=spot_count) return;
        if (map_visible && !map_input) render(93);
        printf("SPOT_SHOWN %s\n",map_event);
        fflush(stdout);
        return;
    }
    bool update=!strncmp(line,"MAP_UPDATE ",11);
    if (update || !strncmp(line,"MAP ",4)) {
        char event[17], status_text[12], label[100] = "";
        if (sscanf(line+(update?11:4),"%16[0-9a-f] %11s %99[^\n]",event,status_text,label)<2 ||
            strlen(event)!=16 || (strcmp(status_text,"confirm") && strcmp(status_text,"loading")
            && strcmp(status_text,"error"))) return;
        // A replay can update the cached route without undoing a local Home tap.
        bool open_map=!update && strcmp(map_event,event);
        strcpy(map_event,event);
        spots_open=false;
        strcpy(map_status,status_text);
        strcpy(map_label,label);
        map_used=0;
        if (!map_pixels) map_pixels=heap_caps_malloc(MAP_BYTES,MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        if (open_map || (map_visible && !map_input)) render(93);
        return;
    }
    if (!strncmp(line,"PX ",3)) {
        if (!map_pixels || strcmp(map_status,"loading") || strlen(line+3)!=104 ||
            map_used+52>MAP_BYTES) return;
        for (int i=3;i<107;i+=2) {
            int a=hex_digit(line[i]), b=hex_digit(line[i+1]);
            if (a<0 || b<0) return;
            map_pixels[map_used++]=(a<<4)|b;
        }
        return;
    }
    if (!strcmp(line,"MAP_ACK")) {
        printf("PIXELS %u\n",(unsigned)map_used);
        fflush(stdout);
        return;
    }
    if (!strncmp(line,"MAP_END ",8)) {
        unsigned long crc;
        if (map_used==MAP_BYTES && sscanf(line+8,"%lx",&crc)==1 &&
            esp_rom_crc32_le(0,map_pixels,map_used)==crc) {
            map_image=rgb565(map_pixels,512,260);
            strcpy(map_status,"ready");
            bool show=map_visible && !map_input;
            if (show) render(93);
            printf("%s %s\n",show?"DISPLAYED":"MAP_CACHED",map_event);
            fflush(stdout);
        }
        return;
    }
    if (!strncmp(line,"BRIEF ",6)) {
        staged_size=0;
        if (sscanf(line+6,"%d %d %16[0-9a-f] %lu",&staged_page,&staged_draft,
                   staged_event,&staged_crc)!=4 || (staged_page!=1 && staged_page!=91 && staged_page!=92))
            staged_page=0;
        return;
    }
    if (staged_page && !strncmp(line,"PART ",5)) {
        for (char *p=line+5; *p; p+=2) {
            unsigned byte;
            if (!p[1] || staged_size>=sizeof(staged)-1 || sscanf(p,"%2x",&byte)!=1 || !byte) {
                staged_page=0;
                return;
            }
            staged[staged_size++]=(char)byte;
        }
        return;
    }
    if (staged_page && !strcmp(line,"DISPLAY")) {
        if (staged_size && esp_rom_crc32_le(0,(const uint8_t *)staged,staged_size)==staged_crc) {
            staged[staged_size]=0;
            strcpy(brief,staged);
            publishing=staged_draft==2 && staged_page==92;
            publish_result=staged_draft==3 && staged_page==92;
            strcpy(review_event,staged_draft==1 && staged_page==92?staged_event:"");
            if (staged_page==1) {
                if (strcmp(recipe_event,staged_event)) {
                    strcpy(recipe_event,staged_event);
                    recipe_scroll[0]=recipe_scroll[1]=0;
                } else if (recipe_body) {
                    recipe_scroll[show_ingredients]=lv_obj_get_scroll_y(recipe_body);
                }
                show_ingredients=staged_draft==4;
            }
            brief_page=staged_page;
            render(brief_page);
            printf("DISPLAYED %s\n",staged_event);
            fflush(stdout);
        }
        staged_page=0;
        return;
    }
    if (!strcmp(line,"DECISION_ERROR")) {
        publishing=false;
        publish_result=true;
        strcpy(brief,"Check LinkedIn connection and publication status on the browser panel.");
        brief_page=92;
        review_event[0]=0;
        render(92);
        return;
    }
    if (!strncmp(line,"MENU ",5)) {
        received=0;
        if (sscanf(line+5,"%19s %d",incoming_status,&expected)!=2 || expected<0 || expected>20)
            expected=-1;
    } else if (!strncmp(line,"ITEM ",5) && received<expected) {
        offer_t *item=&incoming[received];
        if (sscanf(line+5,"%8d|%54[^|]|%44[^|]|%20[^|]",&item->paise,item->dish,item->store,item->eta)==4
            && item->paise>0) received++;
        else expected=-1;
    } else if (!strcmp(line,"END") && expected>=0) {
        if (received==expected) {
            count=received;
            memcpy(offers,incoming,sizeof(offers));
            memcpy(status,incoming_status,sizeof(status));
            scroll_offset=0;
            has_live_menu=true;
            render(100);
        }
        expected=-1;
    }
}
