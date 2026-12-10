#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

// Stylized market and delayed cash settlement. Prices and amounts are synthetic units.
constexpr int N=100, M=50;
struct Payment { uint64_t due, seq; int from, to; double amount; };
struct Earlier { bool operator()(const Payment& a,const Payment& b) const {return a.due>b.due || (a.due==b.due && a.seq>b.seq);} };
struct Institution { double cash=100000, margin=0, unmet=0, paid=0; std::array<double,M> position{}; };
int main(int argc,char** argv) try {
    const uint64_t events=argc>1?std::stoull(argv[1]):1000000;
    const uint64_t seed=argc>2?std::stoull(argv[2]):42;
    const std::filesystem::path out=argc>3?argv[3]:"results";
    if(!events) throw std::invalid_argument("events must be positive");
    std::filesystem::create_directories(out);
    std::mt19937_64 rng(seed); std::normal_distribution<double> normal; std::uniform_real_distribution<double> uniform(0,1);
    std::array<Institution,N> banks{}; std::array<double,M> prices{}; prices.fill(100.0);
    std::array<std::array<double,N>,N> exposure{}, window_exposure{};
    std::ofstream temporal(out/"temporal_exposures.csv"); temporal<<"window,from,to,notional\n"<<std::setprecision(12);
    const uint64_t window_size=std::max<uint64_t>(1,(events+9)/10);
    auto snapshot=[&](uint64_t window){ for(int i=0;i<N;++i)for(int j=0;j<N;++j)if(window_exposure[i][j]>0)temporal<<window<<','<<i<<','<<j<<','<<window_exposure[i][j]<<'\n'; window_exposure={}; };
    std::priority_queue<Payment,std::vector<Payment>,Earlier> queue;
    uint64_t settled=0, delayed=0, margin_calls=0, trades=0; double market_factor=0, total_unmet=0;
    auto start=std::chrono::steady_clock::now();
    auto settle=[&](uint64_t time){while(!queue.empty()&&queue.top().due<=time){auto p=queue.top();queue.pop(); auto& a=banks[p.from];auto& b=banks[p.to];double paid=std::min(a.cash,p.amount); a.cash-=paid;b.cash+=paid;a.paid+=paid;double missing=p.amount-paid;a.unmet+=missing;total_unmet+=missing; if(missing>1e-9)++delayed; ++settled;}};
    for(uint64_t t=0;t<events;++t){
        settle(t);
        if(t && t%window_size==0)snapshot(t/window_size-1);
        int asset=int(rng()%M);
        auto participant=[&](){return uniform(rng)<.35?int(rng()%10):int(rng()%N);};
        int buyer=participant(),seller=participant();while(seller==buyer)seller=participant();
        // Persistent market-wide factor induces common instrument returns.
        market_factor=.95*market_factor+std::sqrt(1-.95*.95)*normal(rng);
        double r=.0005*(.8*market_factor+.6*normal(rng));
        double old=prices[asset]; prices[asset]=std::clamp(old*std::exp(r),1.0,10000.0);
        double qty=1+int(rng()%5), spread=.0005+.002*std::abs(market_factor);
        double value=qty*prices[asset]*(1+spread/2);
        if(uniform(rng)<.7){
            banks[buyer].position[asset]+=qty;banks[seller].position[asset]-=qty;
            queue.push({t+1+rng()%64,t,buyer,seller,value});exposure[buyer][seller]+=value;window_exposure[buyer][seller]+=value;++trades;
        }else{
            auto& b=banks[buyer];
            // Per-asset incremental margin call proxy; margin is segregated cash.
            double target=0; for(int j=0;j<M;++j)target+=.10*std::abs(b.position[j])*prices[j];
            double change=target-b.margin;
            if(change>0){double paid=std::min(b.cash,change);b.cash-=paid;b.margin+=paid;b.unmet+=change-paid;total_unmet+=change-paid;++margin_calls;}
            else {b.cash-=change;b.margin+=change;}
        }
    }
    snapshot((events-1)/window_size);
    settle(events+64);
    double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    double cash=0,margin=0;for(auto& b:banks){cash+=b.cash;margin+=b.margin;if(b.cash< -1e-8||b.margin< -1e-8)throw std::runtime_error("negative balances");}
    if(std::abs(cash+margin-N*100000.0)>1e-5 || settled!=trades)throw std::runtime_error("conservation or event count failure");
    std::ofstream b(out/"institutions.csv"), e(out/"exposures.csv"), s(out/"simulation.json");
    b<<"institution,cash,margin,unmet,paid\n"<<std::setprecision(12); e<<"from,to,notional\n"<<std::setprecision(12);
    for(int i=0;i<N;++i){auto& x=banks[i];b<<i<<','<<x.cash<<','<<x.margin<<','<<x.unmet<<','<<x.paid<<'\n';for(int j=0;j<N;++j)if(exposure[i][j]>0)e<<i<<','<<j<<','<<exposure[i][j]<<'\n';}
    s<<std::setprecision(12)<<"{\n  \"events\": "<<events<<",\n  \"seed\": "<<seed<<",\n  \"instruments\": "<<M<<",\n  \"institutions\": "<<N<<",\n  \"trades\": "<<trades<<",\n  \"settlements\": "<<settled<<",\n  \"partially_unpaid_settlements\": "<<delayed<<",\n  \"margin_calls\": "<<margin_calls<<",\n  \"unmet_cash_obligations\": "<<total_unmet<<",\n  \"cash_plus_margin\": "<<cash+margin<<",\n  \"elapsed_seconds\": "<<seconds<<",\n  \"events_per_second\": "<<events/seconds<<"\n}\n";
    std::cout<<events<<" events, "<<settled<<" settlements, "<<events/seconds<<" events/s\n";
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
