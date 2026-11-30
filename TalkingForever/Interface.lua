local addonName, TF = ...
local t = TF.t
local categories = {"ASK","LAST","SAY","YELL","PARTY","RAID","GUILD","OFFICER","INSTANCE_CHAT"}
local panel, minimap, popup, category
local companionURL = "https://github.com/trevonerd/talking-forever"
local companionDialog = "TALKINGFOREVER_COMPANION_SETUP"
local welcomeShown

StaticPopupDialogs[companionDialog] = {
    text="|cffffcc66Talking Forever|r\n\nStart the Windows companion to use voice dictation.",
    subText="Select the link and press Ctrl+C. Open Releases on GitHub to download the app.",
    button1="Select link",
    button2=CLOSE,
    hasEditBox=true,
    editBoxWidth=330,
    maxLetters=255,
    timeout=0,
    whileDead=true,
    hideOnEscape=true,
    OnShow=function(dialog)
        local box=dialog:GetEditBox()
        box:SetText(companionURL)
        box:ClearFocus()
    end,
    OnAccept=function(dialog)
        local box=dialog:GetEditBox()
        box:SetText(companionURL)
        box:SetFocus()
        box:HighlightText()
        return true
    end,
    EditBoxOnEscapePressed=StaticPopup_StandardEditBoxOnEscapePressed,
}

local function showSetup()
    return StaticPopup_FindVisible(companionDialog) or StaticPopup_Show(companionDialog)
end

local function remindSetup()
    if TF.companionReady then return end
    if InCombatLockdown() then C_Timer.After(30,remindSetup); return end
    if not welcomeShown then
        if GetCurrentKeyBoardFocus() or not showSetup() then
            C_Timer.After(5,remindSetup)
            return
        end
        welcomeShown=true
    end
    TF.notice("Start the Windows companion to dictate. Download link: /tf setup.")
    C_Timer.After(600,remindSetup)
end
function TF.choosingDestination()
    return popup and popup:IsShown()
end
local function label(parent, text, x, y, font)
    local s = parent:CreateFontString(nil,"ARTWORK",font or "GameFontHighlight")
    s:SetPoint("TOPLEFT",x,y)
    s:SetText(text)
    return s
end
local function button(parent, text, x, y, w, action)
    local b = CreateFrame("Button",nil,parent,"UIPanelButtonTemplate")
    b:SetPoint("TOPLEFT",x,y)
    b:SetSize(w,26)
    b:SetText(text)
    b:SetScript("OnClick",action)
    return b
end
function TF.choose()
    if not popup then
        popup = CreateFrame("Frame",nil,UIParent,"BackdropTemplate")
        popup:Hide()
        popup:SetSize(330,338)
        popup:SetPoint("CENTER")
        popup:SetFrameStrata("DIALOG")
        popup:EnableMouse(true)
        popup:SetBackdrop({bgFile="Interface\\DialogFrame\\UI-DialogBox-Background",edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border",edgeSize=24,insets={left=5,right=5,top=5,bottom=5}})
        label(popup,t("Choose a chat destination","Scegli una destinazione"),18,-20,"GameFontNormalLarge")
        local routes={}
        for i=3,#categories do
            local kind=categories[i]
            routes[kind]=button(popup,TF.labels[kind],18+((i-3)%2)*150,-50-math.floor((i-3)/2)*30,144,function()
                if not TF.available({kind=kind}) then return end
                popup:Hide()
                TF.prepare({kind=kind})
            end)
        end
        local target=CreateFrame("EditBox",nil,popup,"InputBoxTemplate")
        target:SetPoint("TOPLEFT",23,-214)
        target:SetSize(280,25)
        target:SetAutoFocus(false)
        target:SetMaxLetters(80)
        target:SetScript("OnEscapePressed",function() popup:Hide() end)
        label(popup,t("Player name or joined channel name / number","Nome del giocatore o nome / numero del canale"),19,-188)
        local function typedDestination(kind)
            local value=strtrim(target:GetText())
            if value=="" then return end
            if kind=="CHANNEL" then
                local query=value
                if value:match("^%d+$") then
                    query=tonumber(value)
                    if query<1 or query>2147483647 then return end
                end
                local id,name=GetChannelName(query)
                if issecretvalue and (issecretvalue(id) or issecretvalue(name)) then return end
                if id and id>0 and name then return {kind=kind,target=name} end
            elseif not value:find("[%s/|]") and not value:match("^%d") then
                return {kind=kind,target=value}
            end
        end
        local function addressed(kind)
            local dest=typedDestination(kind)
            if not dest then return end
            popup:Hide()
            TF.prepare(dest)
        end
        local whisper=button(popup,TF.labels.WHISPER,18,-248,144,function() addressed("WHISPER") end)
        local channel=button(popup,TF.labels.CHANNEL,168,-248,144,function() addressed("CHANNEL") end)
        button(popup,CLOSE,18,-291,120,function() popup:Hide() end)
        local function updateAddressed()
            whisper:SetEnabled(typedDestination("WHISPER")~=nil)
            channel:SetEnabled(typedDestination("CHANNEL")~=nil)
        end
        local function refresh()
            if not popup:IsShown() then return end
            for kind,control in pairs(routes) do
                control:SetEnabled(TF.available({kind=kind}) and true or false)
            end
            updateAddressed()
        end
        popup:RegisterEvent("GROUP_ROSTER_UPDATE")
        popup:RegisterEvent("PLAYER_GUILD_UPDATE")
        popup:RegisterEvent("GUILD_RANKS_UPDATE_ACTIVE_PLAYER")
        popup:RegisterEvent("GUILD_ROSTER_UPDATE")
        popup:RegisterEvent("CHANNEL_UI_UPDATE")
        popup:SetScript("OnEvent",refresh)
        popup:SetScript("OnShow",refresh)
        target:SetScript("OnTextChanged",updateAddressed)
        popup:SetScript("OnHide",function() target:ClearFocus(); target:SetText("") end)
    end
    popup:Show()
end
function TalkingForever_Settings()
    if category then Settings.OpenToCategory(category:GetID()) end
end

-- Match the outward offset used by other minimap buttons.
local mapButtonOffset=5
local corners={
    SQUARE="0000", ["CORNER-TOPLEFT"]="0001", ["CORNER-TOPRIGHT"]="0010",
    ["CORNER-BOTTOMLEFT"]="0100", ["CORNER-BOTTOMRIGHT"]="1000",
    ["SIDE-LEFT"]="0101", ["SIDE-RIGHT"]="1010", ["SIDE-TOP"]="0011",
    ["SIDE-BOTTOM"]="1100", ["TRICORNER-TOPLEFT"]="0111", ["TRICORNER-TOPRIGHT"]="1011",
    ["TRICORNER-BOTTOMLEFT"]="1101", ["TRICORNER-BOTTOMRIGHT"]="1110",
}
local function placeMapButton()
    local angle=math.rad(TF.db.mapAngle or 225)
    local dx,dy=math.cos(angle),math.sin(angle)
    local w=Minimap:GetWidth()/2+mapButtonOffset
    local h=Minimap:GetHeight()/2+mapButtonOffset
    local shape=corners[GetMinimapShape and GetMinimapShape() or "ROUND"]
    local corner=1+(dx<0 and 1 or 0)+(dy>0 and 2 or 0)
    local radius
    if shape and shape:sub(corner,corner)=="0" then
        radius=1/math.max(math.abs(dx)/w,math.abs(dy)/h)
    else
        radius=1/math.sqrt((dx/w)^2+(dy/h)^2)
    end
    minimap:ClearAllPoints()
    minimap:SetPoint("CENTER",Minimap,"CENTER",dx*radius,dy*radius)
end
local function dragMapButton()
    local cx,cy=Minimap:GetCenter()
    if not cx or not cy then return end
    local x,y=GetCursorPosition()
    local scale=Minimap:GetEffectiveScale()
    local dx,dy=x/scale-cx,y/scale-cy
    local distance=math.sqrt(dx*dx+dy*dy)
    if distance<1 then return end
    TF.db.mapAngle=math.deg(math.atan2(dy,dx))
    placeMapButton()
end
local function setup()
    TalkingForeverDB = type(TalkingForeverDB) == "table" and TalkingForeverDB or {}
    TF.db = TalkingForeverDB
    if TF.db.enabled == nil then TF.db.enabled = true end
    if type(TF.db.mapAngle) ~= "number" then TF.db.mapAngle=nil end
    TF.db.mapGap=nil
    if not tContains(categories, TF.db.destination) then TF.db.destination="ASK" end
    local mic=CreateFrame("Button","TalkingForeverMicrophone",UIParent)
    mic:SetSize(40,40)
    mic:SetFrameStrata("MEDIUM")
    mic:SetClampedToScreen(true)
    mic:SetMovable(true)
    local function slotTexture(layer, atlas, fallback)
        local texture=mic:CreateTexture(nil,layer)
        texture:SetAllPoints()
        if C_Texture and C_Texture.GetAtlasInfo(atlas) then texture:SetAtlas(atlas)
        elseif fallback then texture:SetTexture(fallback)
        else texture:SetColorTexture(.07,.05,.03,.97) end
        return texture
    end
    slotTexture("BACKGROUND","UI-HUD-ActionBar-IconFrame-Background")
    mic:SetNormalTexture(slotTexture("OVERLAY","UI-HUD-ActionBar-IconFrame","Interface\\Buttons\\UI-Quickslot2"))
    mic:SetPushedTexture(slotTexture("OVERLAY","UI-HUD-ActionBar-IconFrame-Down","Interface\\Buttons\\UI-Quickslot-Depress"))
    mic:SetHighlightTexture(slotTexture("HIGHLIGHT","UI-HUD-ActionBar-IconFrame-Mouseover","Interface\\Buttons\\ButtonHilight-Square"))
    mic:GetHighlightTexture():SetAlpha(.65)
    local glyph=mic:CreateTexture(nil,"ARTWORK")
    glyph:SetTexture("Interface\\AddOns\\TalkingForever\\MicrophoneGlyph")
    glyph:SetSize(22,22)
    -- Center on the visible slot frame, accounting for the atlas padding.
    glyph:SetPoint("CENTER",mic,"CENTER",-1.5,.5)

    local channelTag=CreateFrame("Frame",nil,mic,"BackdropTemplate")
    channelTag:SetHeight(16)
    channelTag:SetPoint("BOTTOM",mic,"TOP",0,3)
    channelTag:SetClampedToScreen(true)
    channelTag:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",edgeFile="Interface\\Tooltips\\UI-Tooltip-Border",
        edgeSize=7,insets={left=2,right=2,top=2,bottom=2}})
    channelTag:SetBackdropColor(.06,.052,.04,.96)
    local channelText=channelTag:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall")
    channelText:SetPoint("LEFT",7,0)
    channelText:SetPoint("RIGHT",-7,0)
    channelText:SetJustifyH("CENTER")
    channelText:SetWordWrap(false)
    channelTag:Hide()
    local shownRoute, shownDraft, shownPaused, shownLabel, shownColor
    local above=true
    local function showMicDestination(route, hasActiveChat, paused)
        shownDraft=route~=nil
        shownPaused=paused
        local blocked=not TF.db.enabled or InCombatLockdown() or (hasActiveChat and not route)
        shownRoute=route
        if not blocked and not shownRoute then shownRoute=TF.resolveDestination({kind=TF.db.destination}) end
        local name,key
        if shownRoute then
            name=shownRoute.channel and shownRoute.target or TF.labels[shownRoute.kind]
            key=shownRoute.channel and "CHANNEL"..shownRoute.channel or shownRoute.kind
        elseif not blocked then
            name=t("Choose channel","Scegli canale")
        end
        if name~=shownLabel or key~=shownColor then
            shownLabel,shownColor=name,key
            if name then
                channelText:SetText(name)
                channelTag:SetWidth(math.max(32,math.min(104,14+channelText:GetUnboundedStringWidth())))
                local color=key and ChatTypeInfo and ChatTypeInfo[key]
                local r,g,b=.98,.80,.55
                if color then r,g,b=color.r,color.g,color.b end
                channelText:SetTextColor(.54+.46*r,.54+.46*g,.52+.46*b)
                channelTag:SetBackdropBorderColor(.24+.3*r,.21+.3*g,.17+.3*b,.85)
            end
            channelTag:SetShown(name~=nil)
        end
        local top=mic:GetTop()
        if top then
            local hasRoom=UIParent:GetTop()-top>=19
            if above~=hasRoom then
                above=hasRoom
                channelTag:ClearAllPoints()
                if above then channelTag:SetPoint("BOTTOM",mic,"TOP",0,3)
                else channelTag:SetPoint("TOP",mic,"BOTTOM",0,-3) end
            end
        end
    end
    showMicDestination(nil,false)
    local function placeMic()
        mic:ClearAllPoints()
        local x,y=TF.db.micX,TF.db.micY
        if type(x)=="number" and type(y)=="number" and x>=0 and x<=1 and y>=0 and y<=1 then
            mic:SetPoint("CENTER",UIParent,"BOTTOMLEFT",x*UIParent:GetWidth(),y*UIParent:GetHeight())
        else
            mic:SetPoint("RIGHT",UIParent,"RIGHT",-52,0)
        end
    end
    placeMic()
    UIParent:HookScript("OnSizeChanged",placeMic)
    mic:Hide()
    panel = CreateFrame("Frame")
    panel.name = "Talking Forever"
    label(panel,"Talking Forever",20,-20,"GameFontNormalHuge")
    local info=label(panel,"",20,-60)
    info:SetWidth(475)
    info:SetJustifyH("LEFT")
    local function check(key,en,it,y,changed)
        local c=CreateFrame("CheckButton",nil,panel,"UICheckButtonTemplate")
        c:SetPoint("TOPLEFT",18,y)
        c:SetChecked(TF.db[key])
        local s=label(panel,t(en,it),57,y-9)
        c:SetScript("OnClick",function(self)
            TF.db[key]=self:GetChecked() and true or false
            if changed then changed() end
        end)
    end
    check("enabled","Let Talking Forever open and fill WoW chat","Consenti a Talking Forever di aprire la chat e scriverci",-113)
    local function updateFloatingMic()
        local mapOpen=WorldMapFrame and WorldMapFrame:IsShown()
        mic:SetShown(TF.companionReady and not TF.db.hideMic and not mapOpen or false)
    end
    local function updateMicrophones()
        updateFloatingMic()
        minimap:SetShown(TF.companionReady and not TF.db.hideMap or false)
        if TF.companionReady then
            info:SetText(t("Click the floating microphone to open chat and dictate. Review the message, then press Enter to send.",
                "Fai clic sul microfono mobile per aprire la chat e dettare. Controlla il messaggio e premi Invio per inviarlo."))
        else
            info:SetText(t("Start the Windows companion to enable the microphones. Type /tf setup for download instructions.",
                "Avvia il companion Windows per attivare i microfoni. Digita /tf setup per le istruzioni di download."))
        end
    end
    check("hideMap","Hide minimap button","Nascondi il pulsante minimappa",-145,updateMicrophones)
    check("hideMic","Hide floating microphone","Nascondi il microfono mobile",-177,updateMicrophones)
    label(panel,t("When the microphone opens chat","Quando il microfono apre la chat"),20,-234,"GameFontNormalLarge")
    local menu=CreateFrame("DropdownButton",nil,panel,"WowStyle1DropdownTemplate")
    menu:SetPoint("TOPLEFT",20,-262)
    menu:SetWidth(238)
    local help=label(panel,"",20,-300)
    help:SetWidth(470)
    help:SetJustifyH("LEFT")
    local function updateDestination()
        local choice=TF.db.destination
        if choice=="LAST" then
            help:SetText(t("Reopens the last channel or player you wrote to since login or /reload. If unavailable, you choose again.",
                "Riapre l’ultimo canale o giocatore a cui hai scritto dopo l’accesso o /reload. Se non è disponibile, scegli di nuovo."))
        elseif choice=="ASK" then
            help:SetText(t("Choose the channel or whisper recipient each time. An open chat keeps its recipient.",
                "Ogni volta scegli un canale o il destinatario di un sussurro. Una chat già aperta mantiene il destinatario."))
        else
            help:SetText(t("Used when chat is closed. If this channel is unavailable, you can choose another.",
                "Vale a chat chiusa. Se questo canale non è disponibile, puoi sceglierne un altro."))
        end
    end
    local disabledHint={
        LAST=t("Send a chat message to make its destination available.","Invia un messaggio in chat per poter riusare la sua destinazione."),
        PARTY=t("Requires a party.","Richiede un gruppo."),
        RAID=t("Requires a raid.","Richiede un'incursione."),
        GUILD=t("Requires permission to write in guild chat.","Richiede il permesso di scrivere nella chat di gilda."),
        OFFICER=t("Requires permission to write in officer chat.","Richiede il permesso di scrivere nella chat degli ufficiali."),
        INSTANCE_CHAT=t("Requires an instance group.","Richiede un gruppo d'istanza."),
    }
    local function canChoose(kind)
        return kind=="ASK" or TF.resolveDestination({kind=kind})~=nil
    end
    local function destinationChoices(root)
        for _,kind in ipairs(categories) do
            local radio=root:CreateRadio(TF.labels[kind],function(value) return TF.db.destination==value end,function(value)
                if not canChoose(value) then return end
                TF.db.destination=value
                updateDestination()
                menu:Update()
            end,kind)
            local hint=disabledHint[kind]
            if hint then
                radio:SetEnabled(function() return canChoose(kind) end)
                radio:SetOnEnter(function(frame,description)
                    if canChoose(kind) then return end
                    MenuUtil.ShowTooltipEx(frame,description:GetTooltipFrame(),function(tooltip)
                        tooltip:SetText(hint,nil,nil,nil,nil,true)
                    end)
                end)
            end
        end
    end
    menu:SetDefaultText(TF.labels[TF.db.destination])
    menu:SetupMenu(function(_,root) destinationChoices(root) end)
    local function showDestinationMenu(owner)
        GameTooltip:Hide()
        MenuUtil.CreateContextMenu(owner,function(_,root)
            root:CreateTitle(t("Automatic chat destination","Destinazione automatica"))
            destinationChoices(root)
            if owner==mic then
                root:CreateDivider()
                root:CreateCheckbox(t("Lock microphone position","Blocca posizione"),function() return TF.db.lockMic end,
                    function() TF.db.lockMic=not TF.db.lockMic end)
                root:CreateButton(t("Reset microphone position","Ripristina posizione"),function()
                    TF.db.micX,TF.db.micY=nil,nil
                    placeMic()
                end)
            end
        end)
    end
    mic:RegisterForClicks("LeftButtonUp","RightButtonUp","MiddleButtonUp")
    mic:RegisterForDrag("LeftButton")
    local micDragged,micMoving=false,false
    mic:SetScript("OnMouseDown",function() micDragged=false end)
    mic:SetScript("OnDragStart",function(self)
        micDragged=true
        if TF.db.lockMic then return end
        micMoving=true
        GameTooltip:Hide()
        self:StartMoving()
    end)
    local function stopMicDrag(self)
        if not micMoving then return end
        micMoving=false
        self:StopMovingOrSizing()
        local x,y=self:GetCenter()
        local left,bottom=UIParent:GetLeft(),UIParent:GetBottom()
        local width,height=UIParent:GetSize()
        if x and y and left and bottom and width>0 and height>0 then
            TF.db.micX=math.max(0,math.min(1,(x-left)/width))
            TF.db.micY=math.max(0,math.min(1,(y-bottom)/height))
            placeMic()
        end
    end
    mic:SetScript("OnDragStop",stopMicDrag)
    mic:SetScript("OnHide",stopMicDrag)
    mic:SetScript("OnClick",function(self,which)
        if micDragged then micDragged=false; return end
        if which=="RightButton" then showDestinationMenu(self)
        elseif which=="MiddleButton" then TF.micAction(3)
        elseif not TF.db.enabled then
            TF.notice("Enable chat integration in Talking Forever settings.","Abilita l’integrazione della chat nelle impostazioni di Talking Forever.")
        else
            TF.focusPausedDraft()
            TF.micAction(1)
        end
    end)
    mic:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_LEFT")
        GameTooltip:AddLine("Talking Forever")
        if shownRoute then
            local name=TF.labels[shownRoute.kind]
            if shownRoute.target then name=name.." · "..shownRoute.target end
            GameTooltip:AddLine((shownDraft and t("Current draft: ","Bozza aperta: ") or
                t("Next draft: ","Prossima bozza: "))..name)
        elseif shownLabel then
            GameTooltip:AddLine(t("Choose a destination when chat opens.","Scegli la destinazione quando si apre la chat."))
        else
            GameTooltip:AddLine(t("No chat destination available.","Nessuna destinazione disponibile."))
        end
        if shownPaused then
            GameTooltip:AddLine(t("Left-click to return to the draft.","Clic sinistro per tornare alla bozza."))
        else
            GameTooltip:AddLine(t("Left-click to start or finish dictation.","Clic sinistro per avviare o terminare la dettatura."))
        end
        GameTooltip:AddLine(t("Right-click to change destination.","Clic destro per cambiare destinazione."))
        GameTooltip:AddLine(t("Middle-click to cancel the current phrase.","Clic centrale per annullare la frase in corso."),1,1,1,true)
        GameTooltip:Show()
    end)
    mic:SetScript("OnLeave",function() GameTooltip:Hide() end)
    updateDestination()
    label(panel,t("WoW shortcuts","Scorciatoie di WoW"),20,-374,"GameFontNormalLarge")
    local keys=label(panel,t("The optional Open chat for dictation binding opens the selected chat. You can assign it in WoW Keybindings. The floating microphone already opens chat.",
        "Il comando facoltativo «Apri la chat per dettare» apre la chat scelta. Puoi assegnarlo dai comandi di WoW. Il microfono mobile apre già la chat."),20,-403)
    keys:SetWidth(470)
    keys:SetJustifyH("LEFT")
    local result=label(panel,t("Find out what a key or mouse button does in WoW.","Scopri cosa fa in WoW un tasto o un pulsante del mouse."),20,-489)
    result:SetWidth(470)
    result:SetJustifyH("LEFT")
    local listen=CreateFrame("EditBox",nil,panel)
    listen:SetAutoFocus(false)
    listen:SetSize(1,1)
    listen:SetPoint("TOPLEFT",20,-482)
    listen:SetMaxLetters(1)
    listen:Hide()
    local probe
    local function finish(key)
        listen:ClearFocus()
        listen:Hide()
        probe:SetText(t("Test a shortcut","Prova una scorciatoia"))
        if not key then result:SetText(""); return end
        if IsShiftKeyDown() then key="SHIFT-"..key end
        if IsControlKeyDown() then key="CTRL-"..key end
        if IsAltKeyDown() then key="ALT-"..key end
        local action=GetBindingAction(key,true)
        local formatted=GetBindingText(key)
        result:SetText((formatted or key).."  —  "..(action and action~="" and
            (_G["BINDING_NAME_"..action] or action) or t("Available in WoW","Libero in WoW")))
    end
    probe=button(panel,t("Test a shortcut","Prova una scorciatoia"),20,-451,230,function()
        if listen:IsShown() then finish(); return end
        listen:Show()
        listen:SetFocus()
        probe:SetText(t("Press a key…","Premi un tasto…"))
        result:SetText(t("Try a key combination or a side mouse button here. Esc cancels.",
            "Premi una combinazione o un pulsante laterale sopra questo pulsante. Esc annulla."))
    end)
    listen:SetScript("OnKeyDown",function(_,key)
        if key=="ESCAPE" then finish()
        elseif not key:match("SHIFT$") and not key:match("CTRL$") and not key:match("ALT$") then finish(key) end
    end)
    probe:HookScript("OnMouseDown",function(_,key)
        if listen:IsShown() and (key=="Button4" or key=="Button5" or key=="MiddleButton" or key=="RightButton") then
            finish(({MiddleButton="BUTTON3",RightButton="BUTTON2"})[key] or key:upper())
        end
    end)
    if listen.EnableGamePadButton then
        listen:EnableGamePadButton(true)
        listen:SetScript("OnGamePadButtonDown",function(_,key) finish(key) end)
    end
    listen:SetScript("OnEditFocusLost",function(self)
        if self:IsShown() then self:Hide(); probe:SetText(t("Test a shortcut","Prova una scorciatoia")) end
    end)
    panel:HookScript("OnHide",function() if listen:IsShown() then finish() end end)
    category=Settings.RegisterCanvasLayoutCategory(panel,panel.name)
    Settings.RegisterAddOnCategory(category)
    minimap=CreateFrame("Button","TalkingForeverMapButton",Minimap)
    minimap:SetSize(31,31)
    minimap:SetFrameStrata("MEDIUM")
    minimap:SetFrameLevel(8)
    local rimSize=AddonCompartmentFrame and 50 or 53
    local back=minimap:CreateTexture(nil,"BACKGROUND")
    back:SetTexture(136467)
    back:SetSize(22,22)
    back:SetPoint("CENTER",minimap,"CENTER")
    local glyph=minimap:CreateTexture(nil,"ARTWORK")
    glyph:SetTexture("Interface\\AddOns\\TalkingForever\\MicrophoneGlyph")
    local glyphSize=rimSize*20/64
    glyph:SetSize(glyphSize,glyphSize)
    glyph:SetPoint("CENTER",back,"CENTER")
    local rim=minimap:CreateTexture(nil,"OVERLAY")
    rim:SetTexture(136430)
    rim:SetSize(rimSize,rimSize)
    -- The opening in the 64 px tracking texture is centered at (19.3,18.4).
    rim:SetPoint("TOPLEFT",minimap,"CENTER",-rimSize*19.3/64,rimSize*18.4/64)
    minimap:SetHighlightTexture(136477)
    placeMapButton()
    Minimap:HookScript("OnSizeChanged",placeMapButton)
    minimap:RegisterForClicks("LeftButtonUp","RightButtonUp")
    minimap:RegisterForDrag("LeftButton")
    local dragged=false
    minimap:SetScript("OnMouseDown",function() dragged=false end)
    minimap:SetScript("OnDragStart",function(self)
        dragged=true
        GameTooltip:Hide()
        self:SetScript("OnUpdate",dragMapButton)
    end)
    minimap:SetScript("OnDragStop",function(self)
        dragMapButton()
        self:SetScript("OnUpdate",nil)
    end)
    minimap:SetScript("OnHide",function(self) self:SetScript("OnUpdate",nil) end)
    minimap:SetScript("OnClick",function(self,which)
        if dragged then dragged=false; return end
        if which=="RightButton" then showDestinationMenu(self)
        else TalkingForever_Settings() end
    end)
    minimap:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_LEFT")
        GameTooltip:AddLine("Talking Forever")
        GameTooltip:AddLine(t("Left-click to open settings.","Clic sinistro per aprire le impostazioni."))
        GameTooltip:AddLine(t("Right-click to choose the automatic chat destination.","Clic destro per scegliere la destinazione automatica."))
        GameTooltip:AddLine(t("Drag around the minimap rim.","Trascina lungo il bordo della minimappa."))
        GameTooltip:Show()
    end)
    minimap:SetScript("OnLeave",function() GameTooltip:Hide() end)
    EventRegistry:RegisterCallback("WorldMapOnShow",updateFloatingMic,mic)
    EventRegistry:RegisterCallback("WorldMapOnHide",updateFloatingMic,mic)
    updateMicrophones()
    TF.initVoiceDraft(mic,showMicDestination,function()
        StaticPopup_Hide(companionDialog)
        updateMicrophones()
        local version=C_AddOns.GetAddOnMetadata(addonName,"Version")
        TF.notice("v" .. version .. " · Windows companion connected. Ready to dictate.")
    end)
    EventRegistry:RegisterCallback("ChatFrame.OnEditBoxPreSendText",function(_,box)
        if TF.db.enabled then TF.remember(box) end
    end,TF)
end
local events=CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:SetScript("OnEvent",function(_,event,name)
    if event=="ADDON_LOADED" and name==addonName then setup()
    elseif event=="PLAYER_LOGIN" then C_Timer.After(5,remindSetup)
    elseif event=="PLAYER_REGEN_DISABLED" then
        if popup then popup:Hide() end
        StaticPopup_Hide(companionDialog)
    end
end)
SLASH_TALKINGFOREVER1="/tf"
SLASH_TALKINGFOREVER2="/talkingforever"
SlashCmdList.TALKINGFOREVER=function(cmd)
    if cmd=="chat" then TalkingForever_OpenDraft()
    elseif cmd=="setup" then showSetup()
    else TalkingForever_Settings() end
end
